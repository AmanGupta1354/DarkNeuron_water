"""SQLite persistence for readings, decisions, watering cycles and controller state."""
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, soil_resistance REAL, temperature_C REAL,
  humidity_pct REAL, rain_flag INTEGER, action TEXT, reason TEXT, probability REAL, entry TEXT);
CREATE TABLE IF NOT EXISTS cycles (
  id INTEGER PRIMARY KEY, start TEXT, minutes INTEGER, reason TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
"""


class Database:
    def __init__(self, path: Path | str):
        self.conn = sqlite3.connect(path, check_same_thread=False)  # callers hold the store lock
        self.conn.executescript(SCHEMA)

    def add_reading(self, entry: dict) -> None:
        r = entry["reading"]
        with self.conn:
            self.conn.execute(
                "INSERT INTO readings (ts, soil_resistance, temperature_C, humidity_pct, rain_flag,"
                " action, reason, probability, entry) VALUES (?,?,?,?,?,?,?,?,?)",
                (r["timestamp"], r["soil_resistance"], r["temperature_C"], r["humidity_pct"], r["rain_flag"],
                 entry["action"], entry["reason"], entry["probability"], json.dumps(entry)),
            )

    def save(self, cycles: list[tuple], state: dict) -> None:
        with self.conn:
            self.conn.executemany("INSERT OR REPLACE INTO cycles VALUES (?,?,?,?,?)", cycles)
            self.conn.executemany(
                "INSERT OR REPLACE INTO state VALUES (?,?)", [(k, json.dumps(v)) for k, v in state.items()]
            )

    def clear_history(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM readings")
            self.conn.execute("DELETE FROM cycles")

    def history(self, limit: int) -> list[dict]:
        rows = self.conn.execute("SELECT entry FROM readings ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(r[0]) for r in reversed(rows)]

    def cycles(self, limit: int) -> list[tuple]:
        rows = self.conn.execute("SELECT * FROM cycles ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return rows[::-1]

    def state(self) -> dict:
        return {k: json.loads(v) for k, v in self.conn.execute("SELECT key, value FROM state")}

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
