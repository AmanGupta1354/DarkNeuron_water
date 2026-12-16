from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import main
from app.agent import Controller
from app.database import Database
from app.model import IrrigationModel
from app.store import Store


def reading(soil, hour=6, rain=0, temp=25.0):
    return {
        "soil_resistance": soil,
        "temperature_C": temp,
        "humidity_pct": 50.0,
        "rain_flag": rain,
        "timestamp": datetime(2024, 5, 1, hour),
    }


@pytest.fixture
def ctl(tmp_path):
    return Controller(model=IrrigationModel(tmp_path))  # no artifacts: thresholds only


def test_dry_soil_schedules_one_cycle(ctl):
    assert ctl.ingest(reading(700))["action"] == "SCHEDULE"
    assert ctl.ingest(reading(700))["action"] == "KEEP"
    assert len(ctl.store.active()) == 1


@pytest.mark.parametrize("kwargs", [{"soil": 450}, {"soil": 700, "rain": 1}])
def test_wet_or_rain_pauses_scheduled_cycle(ctl, kwargs):
    ctl.ingest(reading(700, hour=12))
    assert ctl.ingest(reading(hour=12, **kwargs))["action"] == "PAUSE"
    assert ctl.store.active() == []
    assert ctl.store.cycles[0].status == "paused"


def test_midday_waits_for_cool_window_unless_critical(ctl):
    ctl.ingest(reading(590, hour=12))
    assert ctl.store.cycles[0].start.hour == 17
    ctl.ingest(reading(700, hour=12))
    assert ctl.store.active()[0].start.hour == 12


def test_between_thresholds_without_model_only_monitors(ctl):
    assert ctl.ingest(reading(550))["action"] == "MONITOR"


def test_operator_pause_wins(ctl):
    ctl.store.manual_pause = True
    assert ctl.ingest(reading(790))["action"] == "PAUSE"


def test_api(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(main, "ctl", Controller(model=IrrigationModel(tmp_path)))
    client = TestClient(main.app)
    body = {"soil_resistance": 700, "temperature_C": 25, "humidity_pct": 50, "rain_flag": 0}
    assert client.post("/api/readings", json=body).json()["latest"]["action"] == "SCHEDULE"
    assert client.post("/api/readings", json={**body, "humidity_pct": 500}).status_code == 422
    assert len(client.post("/api/replay/step?hours=24").json()["history"]) == 25
    assert client.post("/api/chat", json={"message": "pause"}).json()["mode"] == "offline"
    assert client.get("/api/state").json()["manual_pause"] is True
    bad = {"wet_below": 700, "dry_above": 600, "critical_above": 750, "min_minutes": 10, "max_minutes": 45}
    assert client.put("/api/settings", json=bad).status_code == 422


def test_database_survives_restart(tmp_path):
    path = tmp_path / "t.db"
    first = Controller(Store(db=Database(path)), IrrigationModel(tmp_path))
    first.ingest(reading(700))
    second = Controller(Store(db=Database(path)), IrrigationModel(tmp_path))
    assert len(second.store.history) == 1
    assert second.store.cycles[0].minutes == first.store.cycles[0].minutes
    assert second.ingest(reading(700))["action"] == "KEEP"


class RisingForecast:
    def forecast(self, readings):
        return [{"hours": 3, "soil_resistance": 600.0}], "ok"

    def status(self):
        return {"state": "active"}


def test_forecast_schedules_ahead(tmp_path):
    ctl = Controller(model=IrrigationModel(tmp_path), forecaster=RisingForecast())
    out = ctl.ingest(reading(540, hour=4))
    assert out["action"] == "SCHEDULE"
    assert ctl.store.cycles[0].start.hour == 7


def test_test_field_waters_checks_and_reports(monkeypatch):
    monkeypatch.setattr(main, "ctl", Controller())  # trained models, if present
    client = TestClient(main.app)
    first = client.post("/api/test").json()
    assert first["source"] == "test" and len(first["history"]) == 25
    later = client.post("/api/replay/step?hours=72").json()
    stamps = [datetime.fromisoformat(h["reading"]["timestamp"]) for h in later["history"]]
    assert all((b - a).total_seconds() == 3600 for a, b in zip(stamps, stamps[1:]))
    results = [c.get("result") for c in later["cycles"]]
    assert "worked" in results and "no_effect" not in results
    assert later["pump_alert"] is None
    ran = sorted(datetime.fromisoformat(str(c["start"])) for c in later["cycles"] if c["status"] == "done")
    assert all((b - a).total_seconds() >= 3 * 3600 for a, b in zip(ran, ran[1:]))  # time to soak
    assert client.post("/api/reset").json()["source"] == "history"


def test_broken_pump_is_noticed_and_watering_stops(monkeypatch):
    monkeypatch.setattr(main, "ctl", Controller())
    client = TestClient(main.app)
    client.post("/api/test")
    client.post("/api/test/pump", json={"broken": True})
    for _ in range(60):
        out = client.post("/api/replay/step").json()
        if out["pump_alert"]:
            break
    assert out["pump_alert"] and out["latest"]["action"] == "PAUSE"
    fixed = client.post("/api/pause", json={"paused": False}).json()
    assert fixed["pump_alert"] is None and fixed["pump_broken"] is False


def test_crop_changes_when_it_waters(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "ctl", Controller(model=IrrigationModel(tmp_path)))
    client = TestClient(main.app)
    body = {"soil_resistance": 560, "temperature_C": 25, "humidity_pct": 50, "rain_flag": 0}
    client.post("/api/crop", json={"crop": "millet"})
    assert client.post("/api/readings", json=body).json()["latest"]["action"] == "MONITOR"
    client.post("/api/crop", json={"crop": "rice"})
    assert client.post("/api/readings", json=body).json()["latest"]["action"] == "SCHEDULE"


def test_unplugged_sensor_stops_watering(ctl):
    ctl.ingest(reading(600, hour=12))
    entry = ctl.ingest(reading(1023, hour=13))
    assert entry["action"] == "PAUSE" and not entry["sensor"]["ok"]
    assert ctl.store.active() == []
    # three calm hours are needed before the probe is trusted again
    after = [ctl.ingest(reading(600, hour=h))["sensor"]["ok"] for h in (14, 15, 16, 17)]
    assert after == [False, False, False, True]


def test_rain_is_not_mistaken_for_a_fault(ctl):
    ctl.ingest(reading(600, hour=12))
    wet = {**reading(480, hour=13, rain=1, temp=14.0), "humidity_pct": 95.0}
    assert ctl.ingest(wet)["sensor"]["ok"]


def test_test_field_has_no_false_alarms_and_shows_a_fault(monkeypatch):
    monkeypatch.setattr(main, "ctl", Controller())
    client = TestClient(main.app)
    assert client.post("/api/test/fault").status_code == 409
    client.post("/api/test")
    history = client.post("/api/replay/step?hours=72").json()["history"]
    assert all(h["sensor"]["ok"] for h in history)
    assert client.post("/api/test/fault").json()["latest"]["sensor"]["ok"] is False


def test_timer_check_counts_every_day_once_per_hour(monkeypatch):
    monkeypatch.setattr(main, "ctl", Controller())
    out = TestClient(main.app).get("/api/timer").json()
    assert out["days"] == 30 and len(out["hours"]) == 24
    assert all(h["wet"] + h["moist"] + h["dry"] == 30 for h in out["hours"])


def test_recorded_playback_never_judges_the_pump(monkeypatch):
    monkeypatch.setattr(main, "ctl", Controller())
    out = TestClient(main.app).post("/api/replay/step?hours=72").json()
    assert out["pump_alert"] is None
    assert all("result" not in c for c in out["cycles"])


@pytest.mark.parametrize("crop", ["rice", "vegetables", "wheat", "millet"])
def test_demo_buttons_show_a_result_at_once(monkeypatch, crop):
    monkeypatch.setattr(main, "ctl", Controller())
    client = TestClient(main.app)
    client.post("/api/crop", json={"crop": crop})
    client.post("/api/test")
    broken = client.post("/api/test/pump", json={"broken": True}).json()
    assert broken["pump_alert"], f"{crop}: nothing noticed after {broken['skipped']} hours"
    assert client.post("/api/test/pump", json={"broken": False}).json()["pump_alert"] is None
    out = client.post("/api/test/fault", json={"unplugged": True}).json()
    assert out["latest"]["sensor"]["ok"] is False
    assert client.post("/api/replay/step").json()["latest"]["sensor"]["ok"] is False  # stays unplugged
    assert client.post("/api/test/fault", json={"unplugged": False}).json()["latest"]["sensor"]["ok"]
