import numpy as np

from src.config import load
from src.detector import Track
from src.enhance import Enhance, obscure


def test_blur():
    c = load().image
    c.sigma = 2
    f = np.zeros((40, 40, 3), np.uint8)
    f[20, 20] = 255
    out = obscure(f, [Track(1, "person", (5, 5, 35, 35), 1)], c)
    assert out[20, 20, 0] < 255 and out[20, 19, 0] > 0
    c.mode = "night"
    assert Enhance(c).apply(out)[20, 20, 0] > out[20, 20, 0]
