"""Portable SQL storage: PostgreSQL in Compose; SQLite for local tests."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import uuid

SCHEMA = """CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY, event_key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
    alert_name TEXT NOT NULL, service TEXT NOT NULL, severity TEXT NOT NULL,
    summary TEXT NOT NULL, description TEXT NOT NULL, labels_json TEXT NOT NULL,
    starts_at TEXT NOT NULL, created_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
    monitoring_status TEXT NOT NULL, status TEXT NOT NULL,
    root_cause TEXT, resolution TEXT, verified_at TEXT
)"""

def now():
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, sqlite_path=None):
        self.sqlite_path = sqlite_path if sqlite_path is not None else os.getenv("SQLITE_PATH")
        self.postgres = self.sqlite_path is None

    @contextmanager
    def connection(self):
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(os.getenv("DATABASE_URL", ""), row_factory=dict_row, connect_timeout=5)
        else:
            conn = sqlite3.connect(self.sqlite_path, timeout=10)
            conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, conn, sql, params=()):
        return conn.execute(sql.replace("?", "%s") if self.postgres else sql, params)

    def initialize(self):
        with self.connection() as conn:
            self.execute(conn, SCHEMA)
            self.execute(conn, "CREATE INDEX IF NOT EXISTS incidents_created_idx ON incidents(created_at)")
            self.execute(conn, "CREATE INDEX IF NOT EXISTS incidents_status_idx ON incidents(status)")

    def ping(self):
        with self.connection() as conn:
            self.execute(conn, "SELECT 1").fetchone()

    def ingest(self, alerts):
        result = []
        with self.connection() as conn:
            for alert in alerts:
                labels = alert.labels
                annotations = alert.annotations
                fingerprint = alert.fingerprint or hashlib.sha256(json.dumps(labels, sort_keys=True).encode()).hexdigest()
                key = hashlib.sha256(f"{fingerprint}|{alert.startsAt}".encode()).hexdigest()
                stamp = now()
                if alert.status == "resolved":
                    cursor = self.execute(conn, "UPDATE incidents SET monitoring_status='resolved', last_seen_at=? WHERE event_key=?", (stamp, key))
                    row = self.execute(conn, "SELECT id FROM incidents WHERE event_key=?", (key,)).fetchone()
                    result.append({"id": row["id"] if row else None, "outcome": "recovered" if cursor.rowcount else "unknown_recovery"})
                    continue
                ident = str(uuid.uuid4())
                cursor = self.execute(conn, """INSERT INTO incidents (id,event_key,fingerprint,alert_name,service,severity,summary,description,labels_json,starts_at,created_at,last_seen_at,monitoring_status,status)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(event_key) DO NOTHING""",
                    (ident,key,fingerprint,labels.get("alertname","UnknownAlert"),labels.get("service",labels.get("job","unknown")),labels.get("severity","unknown"),annotations.get("summary",""),annotations.get("description",""),json.dumps(labels,sort_keys=True),alert.startsAt,stamp,stamp,"firing","open"))
                created = cursor.rowcount == 1
                if not created:
                    # A stale firing notification must not reopen a recovered occurrence.
                    self.execute(conn, "UPDATE incidents SET last_seen_at=? WHERE event_key=?", (stamp,key))
                row = self.execute(conn, "SELECT id FROM incidents WHERE event_key=?", (key,)).fetchone()
                result.append({"id": row["id"], "outcome": "created" if created else "duplicate"})
        return result

    def get(self, ident):
        with self.connection() as conn:
            row = self.execute(conn, "SELECT * FROM incidents WHERE id=?", (ident,)).fetchone()
            return dict(row) if row else None

    def list(self, status=None, limit=100):
        with self.connection() as conn:
            if status:
                rows = self.execute(conn, "SELECT * FROM incidents WHERE status=? ORDER BY created_at DESC, id DESC LIMIT ?", (status, limit)).fetchall()
            else:
                rows = self.execute(conn, "SELECT * FROM incidents ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def verified(self, exclude):
        with self.connection() as conn:
            rows = self.execute(conn, "SELECT * FROM incidents WHERE status='verified' AND id<>? ORDER BY verified_at DESC, id DESC LIMIT 1000", (exclude,)).fetchall()
            return [dict(row) for row in rows]

    def verify(self, ident, root_cause, resolution):
        with self.connection() as conn:
            cursor = self.execute(conn, "UPDATE incidents SET status='verified', root_cause=?, resolution=?, verified_at=? WHERE id=? AND monitoring_status='resolved' AND status='open'", (root_cause,resolution,now(),ident))
            return cursor.rowcount == 1

    def stats(self):
        with self.connection() as conn:
            row = self.execute(conn, """SELECT COUNT(*) AS total,
                SUM(CASE WHEN status='open' THEN 1 ELSE 0 END) AS open,
                SUM(CASE WHEN status='verified' THEN 1 ELSE 0 END) AS verified,
                SUM(CASE WHEN monitoring_status='firing' THEN 1 ELSE 0 END) AS firing
                FROM incidents""").fetchone()
            return {k: int(v or 0) for k,v in dict(row).items()}
