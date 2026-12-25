import numpy as np
import pytest

from src.config import load
from src.database import Database
from src.detector import Track
from src.ocr import read_plate, watchlisted
from src.reports import challan


def test_reading(tmp_path):
    c = load().plates

    class Fake:
        def __init__(self):
            self.responses = [[], [(None, "KA 01 AB 2345", 0.9)]]

        def readtext(self, img, detail):
            return self.responses.pop(0)

    f = np.zeros((5, 12, 3), np.uint8)
    assert read_plate(c, Fake(), f) == ("KA01AB2345", 0.9)
    c.minimum = 1
    assert read_plate(c, Fake(), f)[0] == "UNREADABLE"
    c.watchlist = tmp_path / "list"
    c.watchlist.write_text("KA01AB2345")
    assert watchlisted("KA 01 AB 2345", c)


def test_approval(tmp_path):
    c = load()
    c.database = tmp_path / "db.sqlite"
    c.evidence = tmp_path
    db = Database(c)
    k = db.log(
        "test",
        Track(1, "car", (0, 0, 1, 1), 1),
        {"colours": {}, "speeds": {}},
        "a",
        "b",
        0,
    )
    with pytest.raises(PermissionError):
        challan(db, k)
    db.review(k, "approved")
    assert challan(db, k).startswith(b"%PDF")
    db.db.close()
