"""Deterministic LangGraph control loop. No LLM decides whether water flows.

assess -> (override | bad sensor | moisture met | rain: pause) or (predict -> forecast -> plan) -> END
"""
from datetime import datetime, timedelta
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import sensor
from .model import Forecaster, IrrigationModel
from .store import Store

COOL_HOURS = (5, 6, 7, 8, 17, 18, 19, 20)


class AgentState(TypedDict, total=False):
    reading: dict
    now: datetime
    block: str | None
    sensor_problem: str | None
    probability: float | None
    forecast: list[dict]
    action: str  # PAUSE | SCHEDULE | KEEP | MONITOR
    reason: str
    trace: list[str]


def next_cool_start(now: datetime) -> datetime:
    t = now.replace(minute=0, second=0, microsecond=0)
    while True:
        t += timedelta(hours=1)
        if t.hour in COOL_HOURS:
            return t


def trusted_history(history: list[dict]) -> list[dict]:
    """Past readings, with distrusted soil values replaced by the last believable one."""
    out, last = [], None
    for h in history:
        r = h["reading"]
        if h.get("sensor", {}).get("ok", True):
            last = r["soil_resistance"]
        out.append(r if last is None else {**r, "soil_resistance": last})
    return out


def build_graph(store: Store, model: IrrigationModel, forecaster: Forecaster):
    limits = sensor.load_limits(model.folder)

    def assess(state: AgentState):
        r, s = state["reading"], store.settings
        now = state["now"]
        store.tick(now)
        moisture = r["soil_resistance"]
        current = {**r, "timestamp": now}
        problem = sensor.check([h["reading"] for h in store.history[-8:]] + [current], limits)
        if store.manual_pause:
            block = "Irrigation is paused by the operator."
        elif problem:
            block = f"{problem} Check the sensor."
        elif moisture <= s.wet_below:
            block = f"Moisture target met (resistance {moisture:.0f} <= {s.wet_below:.0f})."
        elif r["rain_flag"]:
            block = "Rain detected."
        else:
            block = None
        return {
            "block": block,
            "sensor_problem": problem,
            "trace": [f"sensor: {problem or 'reading is believable'}", f"assess: {block or 'no blocking condition'}"],
        }

    def pause(state: AgentState):
        n = store.pause_active(state["block"])
        return {
            "action": "PAUSE",
            "probability": None,
            "forecast": [],
            "reason": state["block"],
            "trace": state["trace"] + [f"pause: stopped {n} cycle(s)"],
        }

    def predict(state: AgentState):
        p = model.probability(state["reading"])
        note = f"predict: P(pump)={p:.2f}" if p is not None else f"predict: model {model.status()['state']}, thresholds only"
        return {"probability": p, "trace": state["trace"] + [note]}

    def forecast(state: AgentState):
        past = trusted_history(store.history)
        current = {**state["reading"], "timestamp": state["now"].isoformat()}
        values, note = forecaster.forecast(past + [current])
        text = ", ".join(f"+{v['hours']}h {v['soil_resistance']:.0f}" for v in values) or note
        return {"forecast": values, "trace": state["trace"] + [f"forecast: {text}"]}

    def plan(state: AgentState):
        r, s, now, p = state["reading"], store.settings, state["now"], state["probability"]
        moisture = r["soil_resistance"]

        def done(action: str, reason: str):
            return {"action": action, "reason": reason, "trace": state["trace"] + [f"plan: {action}"]}

        dry = moisture >= s.dry_above
        wanted = dry or (p is not None and p >= 0.5)
        crossing = next((v for v in state["forecast"] if v["soil_resistance"] >= s.dry_above), None)
        if not wanted and crossing is None:
            return done("MONITOR", f"Soil is between the thresholds (resistance {moisture:.0f}); no new cycle.")

        critical = moisture >= s.critical_above
        if not wanted:  # act early on the forecast
            start = now + timedelta(hours=crossing["hours"])
        else:
            start = now if critical or now.hour in COOL_HOURS else next_cool_start(now)
        existing = store.active()
        if existing:
            c = existing[-1]
            if not (critical and c.status == "scheduled"):
                return done("KEEP", f"Cycle #{c.id} is already {c.status}.")
            store.pause_active("Replaced by an immediate cycle.")

        span = max(s.critical_above - s.wet_below, 1)
        level = moisture if wanted else crossing["soil_resistance"]
        need = min(max((level - s.wet_below) / span, 0), 1)
        minutes = s.min_minutes + need * (s.max_minutes - s.min_minutes)
        if r["temperature_C"] >= 35:
            minutes *= 1.2
        if r["humidity_pct"] >= 75:
            minutes *= 0.85
        minutes = int(round(min(max(minutes, s.min_minutes), s.max_minutes)))

        if dry:
            why = "Soil is dry"
        elif wanted:
            why = f"Model suggests watering (P={p:.2f})"
        else:
            why = f"Forecast: resistance {crossing['soil_resistance']:.0f} in {crossing['hours']} h"
        when = "now" if start == now else f"at {start:%d %b %H:%M}"
        cycle = store.add_cycle(start, minutes, f"{why} (resistance {moisture:.0f}).", now)
        return done("SCHEDULE", f"{why}: cycle #{cycle.id}, {minutes} min, {when}.")

    g = StateGraph(AgentState)
    for name, fn in [("assess", assess), ("pause", pause), ("predict", predict), ("forecast", forecast), ("plan", plan)]:
        g.add_node(name, fn)
    g.add_edge(START, "assess")
    g.add_conditional_edges("assess", lambda st: "pause" if st["block"] else "predict", ["pause", "predict"])
    g.add_edge("predict", "forecast")
    g.add_edge("forecast", "plan")
    g.add_edge("pause", END)
    g.add_edge("plan", END)
    return g.compile()


class Controller:
    def __init__(
        self,
        store: Store | None = None,
        model: IrrigationModel | None = None,
        forecaster: Forecaster | None = None,
    ):
        self.store = store or Store()
        self.model = model or IrrigationModel()
        # A caller that supplies its own model folder gets the forecaster from the same place.
        self.forecaster = forecaster or Forecaster(self.model.folder)
        self.graph = build_graph(self.store, self.model, self.forecaster)

    def ingest(self, reading: dict) -> dict:
        now = reading.get("timestamp") or datetime.now()
        reading = {**reading, "timestamp": now}
        with self.store.lock:
            out = self.graph.invoke({"reading": reading, "now": now})
            entry = {
                "reading": {**reading, "timestamp": now.isoformat()},
                "action": out["action"],
                "sensor": {"ok": out["sensor_problem"] is None, "problem": out["sensor_problem"]},
                "reason": out["reason"],
                "probability": out["probability"],
                "forecast": out["forecast"],
                "trace": out["trace"],
            }
            self.store.record(entry)
        return entry
