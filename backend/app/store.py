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
                 "source": self.source},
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

    def reset(self) -> None:
        self.cycles, self.history = [], []
        self.manual_pause, self.replay_index = False, 0
        self.source = "history"
        self._next_id = 1
        if self.db:
            self.db.clear_history()
        self.save()

    def snapshot(self) -> dict:
        return {
            "settings": asdict(self.settings),
            "manual_pause": self.manual_pause,
            "source": self.source,
            "cycles": [asdict(c) for c in reversed(self.cycles[-20:])],
            "history": self.history[-72:],
            "latest": self.history[-1] if self.history else None,
            "database": {"enabled": self.db is not None, "readings": self.db.count() if self.db else 0},
        }
