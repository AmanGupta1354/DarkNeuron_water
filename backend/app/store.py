"""State for one field: held in memory, saved to SQLite when a database is given."""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from threading import RLock

from .database import Database


@dataclass
class Settings:
    wet_below: float = 520  # resistance at or below this: moisture target already met
    dry_above: float = 580  # at or above this: soil needs water
    critical_above: float = 610  # water now, do not wait for a cool window
    min_minutes: int = 10
    max_minutes: int = 45


# Starting water limits per crop (soil resistance: higher is drier). Not learned from data:
# rice likes wet ground and millets cope with dry ground, so adjust these for the real soil.
CROPS = {
    "rice": (470, 530, 570),
    "vegetables": (500, 560, 595),
    "wheat": (520, 580, 610),
    "millet": (550, 620, 660),
}


@dataclass
class Cycle:
    id: int
    start: datetime
    minutes: int
    reason: str
    status: str = "scheduled"  # scheduled | running | done | paused

    @property
    def end(self) -> datetime:
        return self.start + timedelta(minutes=self.minutes)


@dataclass
class Store:
    settings: Settings = field(default_factory=Settings)
    cycles: list[Cycle] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)
    manual_pause: bool = False
    replay_index: int = 0
    source: str = "history"  # what playback reads: "history" or "test"
    crop: str = "wheat"
    pump_alert: str | None = None  # set when watering did not change the soil
    checks: dict = field(default_factory=dict)  # cycle id -> what the soil did about it
    field_soil: float | None = None  # the test field's true soil, whatever the probe says
    pump_broken: bool = False  # test field only
    sensor_unplugged: bool = False  # test field only
    lock: RLock = field(default_factory=RLock)
    db: Database | None = None
    _next_id: int = 1

    def __post_init__(self) -> None:
        if not self.db:
            return
        saved = self.db.state()
        self.settings = Settings(**saved.get("settings", {}))
        self.manual_pause = saved.get("manual_pause", False)
        self.replay_index = saved.get("replay_index", 0)
        self.source = saved.get("source", "history")
        for key in ("crop", "pump_alert", "checks", "field_soil", "pump_broken", "sensor_unplugged"):
            setattr(self, key, saved.get(key, getattr(self, key)))
        self.history = self.db.history(200)
        self.cycles = [
            Cycle(i, datetime.fromisoformat(start), minutes, reason, status)
            for i, start, minutes, reason, status in self.db.cycles(100)
        ]
        self._next_id = max((c.id for c in self.cycles), default=0) + 1

    def save(self) -> None:
        if self.db:
            self.db.save(
                [(c.id, c.start.isoformat(), c.minutes, c.reason, c.status) for c in self.cycles],
                {"settings": asdict(self.settings), "manual_pause": self.manual_pause, "replay_index": self.replay_index,
                 "source": self.source, "crop": self.crop, "pump_alert": self.pump_alert, "checks": self.checks,
                 "field_soil": self.field_soil, "pump_broken": self.pump_broken,
                 "sensor_unplugged": self.sensor_unplugged},
            )

    def active(self) -> list[Cycle]:
        return [c for c in self.cycles if c.status in ("scheduled", "running")]

    def tick(self, now: datetime) -> None:
        for c in self.active():
            if now >= c.end:
                c.status = "done"
            elif now >= c.start:
                c.status = "running"

    def add_cycle(self, start: datetime, minutes: int, reason: str, now: datetime) -> Cycle:
        cycle = Cycle(self._next_id, start, minutes, reason)
        self._next_id += 1
        self.cycles = (self.cycles + [cycle])[-100:]
        self.tick(now)
        return cycle

    def pause_active(self, reason: str) -> int:
        active = self.active()
        for c in active:
            c.status, c.reason = "paused", reason
        return len(active)

    def record(self, entry: dict) -> None:
        self.history = (self.history + [entry])[-200:]
        if self.db:
            self.db.add_reading(entry)
        self.save()

    def choose_crop(self, crop: str) -> None:
        self.crop = crop
        self.settings.wet_below, self.settings.dry_above, self.settings.critical_above = CROPS[crop]
        self.save()

    def check_of(self, cycle: Cycle) -> dict:
        return self.checks.setdefault(str(cycle.id), {})

    def last_watering(self) -> Cycle | None:
        """The newest cycle that actually ran."""
        return next((c for c in reversed(self.cycles) if c.status in ("running", "done")), None)

    def reset(self) -> None:
        self.cycles, self.history = [], []
        self.manual_pause, self.replay_index = False, 0
        self.source = "history"
        self.pump_alert, self.checks, self.field_soil, self.pump_broken = None, {}, None, False
        self.sensor_unplugged = False
        self._next_id = 1
        if self.db:
            self.db.clear_history()
        self.save()

    def snapshot(self) -> dict:
        return {
            "settings": asdict(self.settings),
            "manual_pause": self.manual_pause,
            "source": self.source,
            "crop": self.crop,
            "pump_alert": self.pump_alert,
            "pump_broken": self.pump_broken,
            "sensor_unplugged": self.sensor_unplugged,
            "cycles": [{**asdict(c), **self.checks.get(str(c.id), {})} for c in reversed(self.cycles[-20:])],
            "history": self.history[-72:],
            "latest": self.history[-1] if self.history else None,
            "database": {"enabled": self.db is not None, "readings": self.db.count() if self.db else 0},
        }
