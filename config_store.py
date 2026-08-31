import json
import sqlite3
import threading

DEFAULTS = {
    "allowed_role_ids":       [],
    "sudo_role_ids":          [],
    "blocked_commands":       [],
    "audit_channel_id":       0,
    "rate_limit_seconds":     2.0,
    "rate_limit_burst":       3,
    "threaded_sessions":      False,
    "thread_archive_minutes": 60,
    "default_container":      "",
}


class ConfigStore:
    def __init__(self, db_path: str = "config.db"):
        self._lock = threading.Lock()
        self.conn  = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        with self._lock:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS guild_config "
                "(guild_id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
            self.conn.commit()

    def get(self, guild_id: int) -> dict:
        with self._lock:
            row = self.conn.execute(
                "SELECT data FROM guild_config WHERE guild_id=?", (guild_id,)
            ).fetchone()
        cfg = dict(DEFAULTS)
        if row:
            try:
                cfg.update(json.loads(row["data"]))
            except Exception:
                pass
        return cfg

    def set(self, guild_id: int, key: str, value) -> dict:
        cfg = self.get(guild_id)
        cfg[key] = value
        self._write(guild_id, cfg)
        return cfg

    def reset(self, guild_id: int):
        with self._lock:
            self.conn.execute("DELETE FROM guild_config WHERE guild_id=?", (guild_id,))
            self.conn.commit()

    def _write(self, guild_id: int, cfg: dict):
        with self._lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO guild_config (guild_id, data) VALUES (?, ?)",
                (guild_id, json.dumps(cfg)))
            self.conn.commit()
