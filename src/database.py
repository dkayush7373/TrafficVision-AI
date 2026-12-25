import csv
import io
import sqlite3
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .alerts import enqueue


def utc():
    return datetime.now(timezone.utc)


def csv_text(rows):
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return out.getvalue()


class Database:
    def __init__(self, c):
        self.c = c
        c.database.parent.mkdir(parents=True, exist_ok=True)
        c.evidence.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(c.database, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS live(id TEXT PRIMARY KEY,ts REAL,vehicles INTEGER,people INTEGER);
        CREATE TABLE IF NOT EXISTS outbox(channel TEXT,key TEXT,body TEXT,due REAL,sent INTEGER,PRIMARY KEY(channel,key));
        CREATE TABLE IF NOT EXISTS violations(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, camera_id TEXT, type TEXT, track_id INTEGER, vehicle_class TEXT, colour TEXT, plate TEXT, plate_conf REAL, speed_kmh REAL, image_path TEXT, clip_path TEXT, status TEXT, video_seconds REAL);
        CREATE TABLE IF NOT EXISTS counts(ts TEXT,camera_id TEXT,class TEXT,in_count INTEGER,out_count INTEGER);
        CREATE TABLE IF NOT EXISTS cameras(id TEXT PRIMARY KEY,name TEXT,source_env_key TEXT,lat REAL,lon REAL);
        """)
        with self.db:
            for key, cam in c.cameras.items():
                self.db.execute(
                    "INSERT OR REPLACE INTO cameras VALUES(?,?,?,?,?)",
                    (key, cam.name, cam.source_env_key, cam.lat, cam.lon),
                )
        self.expire()

    def events(self):
        return [
            dict(row)
            for row in self.db.execute("SELECT * FROM violations ORDER BY id DESC")
        ]

    def counts(self):
        return [
            dict(row) for row in self.db.execute("SELECT * FROM counts ORDER BY ts")
        ]

    def count(self, counts, previous):
        with self.db:
            for (kind, direction), delta in (counts - previous).items():
                self.db.execute(
                    "INSERT INTO counts VALUES (?,?,?,?,?)",
                    (
                        utc().isoformat(),
                        self.c.camera_id,
                        kind,
                        delta if direction == "in" else 0,
                        delta if direction == "out" else 0,
                    ),
                )

    def log(self, kind, t, stats, image, clip, now, plate=None, confidence=None):
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO violations(ts,camera_id,type,track_id,vehicle_class,colour,plate,plate_conf,speed_kmh,image_path,clip_path,status,video_seconds) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    utc().isoformat(),
                    self.c.camera_id,
                    kind,
                    t.id,
                    t.label,
                    stats["colours"].get(t.id),
                    plate,
                    confidence,
                    stats["speeds"].get(t.id),
                    image,
                    clip,
                    "pending_review",
                    now,
                ),
            )
        self.export()
        with self.db:
            enqueue(
                self.db,
                self.c.alerts,
                f"Demo flag #{cursor.lastrowid} {self.c.camera_id} {kind} pending review",
                f"event-{cursor.lastrowid}",
                utc().timestamp(),
            )
        return cursor.lastrowid

    def export(self):
        # Serialize exports across camera workers. Only publish complete files.
        target = self.c.database.with_suffix(".csv")
        temp = target.with_suffix("." + uuid4().hex + ".tmp")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                temp.write_text(csv_text(self.events()), encoding="utf8")
                temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)

    def review(self, key, status):
        if status not in ("approved", "rejected"):
            raise ValueError("Invalid decision")
        with self.db:
            result = self.db.execute(
                "UPDATE violations SET status=? WHERE id=? AND status='pending_review'",
                (status, key),
            )
            if not result.rowcount:
                raise ValueError("Event missing or already reviewed")
        self.export()

    def expire(self):
        limit = (utc() - timedelta(days=self.c.retention_days)).isoformat()
        rows = list(
            self.db.execute(
                "SELECT image_path,clip_path FROM violations WHERE ts<?", (limit,)
            )
        )
        if rows:
            for row in rows:
                for name in row:
                    path = (self.c.evidence / name).resolve()
                    if path.is_relative_to(self.c.evidence.resolve()):
                        path.unlink(missing_ok=True)
            with self.db:
                self.db.execute("DELETE FROM violations WHERE ts<?", (limit,))
            self.export()
