from pathlib import Path

from src.config import load
from src.detector import download
from src.video import process

c = load()
download(Path(c.source), c.sample_url, c.sample_digest)
for state in process(c, c.source, 10):
    pass
assert c.output.stat().st_size and sum(state["counts"].values()) > 0
print(state["counts"], c.output)
