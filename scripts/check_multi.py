"""Exercise two independent pipelines locally without camera credentials."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from src.cameras import locations, settings
from src.config import Camera, load
from src.database import Database
from src.detector import download

from .multi import monitor


def main():
    c = load()
    download(Path(c.source), c.sample_url, c.sample_digest)
    download(c.weights, c.weights_url, c.weights_digest)
    with TemporaryDirectory() as folder:
        c.database = Path(folder) / c.database.name
        c.output = Path(folder) / c.output.name
        c.evidence = Path(folder)
        c.cameras = {}
        for key in ["left", "right"]:
            env = "TEST_SOURCE_" + key
            os.environ[env] = str(c.source)
            c.cameras[key] = Camera(
                name=key, source_env_key=env, lat=0, lon=0, profile=None
            )
        db = Database(c)
        with ThreadPoolExecutor(max_workers=len(c.cameras)) as pool:
            futures = [pool.submit(monitor, c, key, 1) for key in c.cameras]
            for future in futures:
                future.result()
        assert db.db.execute("SELECT count(*) FROM live").fetchone()[0] == len(
            c.cameras
        )
        html = locations(c, db.db)
        for key in c.cameras:
            assert key in html and settings(c, key).output.stat().st_size > 0
        db.db.close()
        print("Two file inputs, independent outputs and map markers verified.")


if __name__ == "__main__":
    main()
