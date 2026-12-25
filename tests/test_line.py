import numpy as np

from src.config import load
from src.counter import CounterLine, Crossing
from src.detector import Track


def test_segment():
    edge = Crossing([(0, 0), (10, 0)], 2)
    assert [edge.step(9, (5, y)) for y in [-4, 1, -1, 3]] == [None, None, None, "in"]
    edge.step(1, (18, 4))
    assert edge.step(1, (18, -4)) is None


def test_once():
    f = np.zeros((100, 100, 3), np.uint8)
    line = CounterLine(load(), f.shape)
    for y in [80, 30, 80]:
        line.update(f, [Track(1, "car", (10, 0, 70, y), 1)])
    assert line.counts == {("car", "out"): 1}
