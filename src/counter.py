from collections import Counter
from math import dist

import cv2


def pixels(points, shape):
    h, w = shape[:2]
    return [(round(x * (w - 1)), round(y * (h - 1))) for x, y in points]


class Crossing:
    """Remember the last point outside the dead band to ignore box jitter."""

    def __init__(self, line, margin):
        self.a, self.b = line
        self.margin = margin
        self.last: dict = {}

    def side(self, p):
        x, y = self.a
        u, v = self.b
        return ((u - x) * (p[1] - y) - (v - y) * (p[0] - x)) / dist(self.a, self.b)

    def step(self, key, p):
        d = self.side(p)
        if abs(d) < self.margin:
            return
        old = self.last.get(key)
        self.last[key] = (p, d)
        if old and old[1] * d < 0:
            prev, s = old
            hit = tuple(a + (b - a) * s / (s - d) for a, b in zip(prev, p))
            if max(dist(hit, self.a), dist(hit, self.b)) <= dist(self.a, self.b):
                return "in" if d > 0 else "out"


class CounterLine:
    def __init__(self, c, shape):
        self.edge = Crossing(pixels(c.line, shape), c.margin)
        self.seen: set[int] = set()
        self.counts: Counter = Counter()

    def update(self, frame, tracks):
        for t in tracks:
            direction = self.edge.step(t.id, t.foot)
            if direction and t.id not in self.seen:
                self.seen.add(t.id)
                self.counts[t.label, direction] += 1
        cv2.line(frame, self.edge.a, self.edge.b, (238, 211, 34), 2)
        for i, ((label, direction), number) in enumerate(sorted(self.counts.items())):
            cv2.putText(
                frame,
                f"{label} {direction} {number}",
                (14, 48 + i * 20),
                0,
                0.52,
                (255, 255, 255),
                2,
            )
