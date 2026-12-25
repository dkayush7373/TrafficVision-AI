import os
from concurrent.futures import ThreadPoolExecutor

from src.cameras import settings
from src.config import load
from src.database import Database, utc
from src.detector import download
from src.video import process


def monitor(c, key, seconds=None):
    config = settings(c, key)
    source = os.environ[c.cameras[key].source_env_key]
    db = Database(config)
    updated = 0.0
    try:
        for state in process(
            config, int(source) if source.isdigit() else source, seconds
        ):
            now = utc().timestamp()
            if now - updated >= c.map_refresh_s:
                s = state["stats"]
                with db.db:
                    db.db.execute(
                        "INSERT OR REPLACE INTO live VALUES(?,?,?,?)",
                        (key, now, s["vehicles"], s["people"]),
                    )
                updated = now
    finally:
        db.db.close()


def main():
    c = load()
    if not c.cameras:
        raise SystemExit("Configure cameras and .env first")
    for key in c.cameras:
        v = settings(c, key)
        download(v.weights, v.weights_url, v.weights_digest)
        if not os.getenv(c.cameras[key].source_env_key):
            raise ValueError(c.cameras[key].source_env_key)
    with ThreadPoolExecutor(max_workers=len(c.cameras)) as pool:
        jobs = [pool.submit(monitor, c, key) for key in c.cameras]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
