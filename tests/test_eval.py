from scripts.evaluate import speed_error
from src.config import SpeedReference


def test_distance_error():
    r = SpeedReference(track_id=2, start=0, duration=2, metres=20)
    assert speed_error(r, [32, 36]) == 2
