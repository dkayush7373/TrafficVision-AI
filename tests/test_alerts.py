from datetime import timedelta

from src.alerts import tick
from src.config import load
from src.database import Database, utc


def test_retry(tmp_path):
    c = load()
    c.database = tmp_path / "log.sqlite"
    c.evidence = tmp_path
    c.alerts.email = True
    c.alerts.report_hour_utc = 0
    db = Database(c).db

    def fail(*args):
        raise OSError()

    now = utc()
    tick(db, c.alerts, now, fail)
    delivered = []
    for s in [0, 61, 62]:
        tick(
            db,
            c.alerts,
            now + timedelta(seconds=s),
            lambda *args: delivered.append(args),
        )
    assert len(delivered) == 1
    db.close()
