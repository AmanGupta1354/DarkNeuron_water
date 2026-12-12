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
