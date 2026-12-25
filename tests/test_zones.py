import numpy as np
import pytest

from src.config import Calibration, load
from src.detector import Track
from src.zones import Zones


def test_projection():
    z = load().zone
    z.calibration = Calibration(
        corners=((0, 0), (1, 0), (1, 1), (0, 1)), width_m=10, length_m=10
    )
    zones = Zones(z, (101, 101))
    assert zones.speed.step(1, (0, 10), 0) is None
    assert zones.speed.step(1, (50, 10), 1) == pytest.approx(18)
    assert zones.speed.step(1, (150, 10), 2) is None


def test_occupancy():
    f = np.zeros((101, 101, 3), np.uint8)
    f[:, :, 2] = 255
    zones = Zones(load().zone, f.shape)
    tracks = [Track(1, "car", (20, 20, 40, 40), 1), Track(2, "person", (0, 0, 5, 6), 1)]
    for now in [0, 1]:
        s = zones.update(f, tracks, now)
    assert s["colours"] == {1: "red"} and s["dwell"] == {1: 1} and s["people"] == 1
    assert s["average"] is None and s["queue"] is None
