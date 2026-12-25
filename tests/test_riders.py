from src.config import load
from src.detector import Track
from src.riders import link


def test_link():
    bike = Track(7, "motorcycle", (10, 50, 100, 100), 1)
    people = [Track(i, "person", (i * 20, 5, i * 20 + 20, 80), 1) for i in (1, 2, 3, 8)]
    assert link([bike, *people], load().riders)[7] == people[:3]
