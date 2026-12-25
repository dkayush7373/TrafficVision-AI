import numpy as np

from src.analytics import Session
from src.config import load


def test_forecast_counts_idle_periods():
    c = load()
    session = Session(c)
    for now, total in [(0, 2), (10, 3), (15, 4)]:
        session.add(
            {
                "frame": np.zeros((2, 2, 3)),
                "tracks": [],
                "time": now,
                "counts": {"cars": total},
            }
        )
    assert session.forecast() == 1 and session.bins == [2, 0, 1, 1]
