from time import sleep

from src.alerts import tick
from src.config import load
from src.database import Database, utc

if __name__ == "__main__":
    c = load()
    if not (c.alerts.email or c.alerts.telegram):
        raise SystemExit("Enable a channel under alerts in config.yaml")
    db = Database(c)
    while True:
        db.expire()
        tick(db.db, c.alerts, utc())
        sleep(c.alerts.retry_seconds)
