from collections import deque
from math import dist, hypot

import cv2
import numpy as np

from ..counter import Crossing, pixels
from ..zones import contains


class Signal:
    def __init__(self, r):
        self.r = r
        self.ratios: deque = deque(maxlen=r.signal_window)
        self.state = "UNKNOWN"
        self.cycle = 0
        self.since = 0.0

    def read(self, frame, now):
        r = self.r
        if r.schedule:
            period = sum(d for _, d in r.schedule)
            elapsed = now % period
            for state, d in r.schedule:
                if elapsed < d:
                    return state, now - elapsed
                elapsed -= d
        if r.manual != "UNKNOWN" or not r.roi:
            return r.manual, None
        (x, y), (a, b) = pixels(r.roi, frame.shape)
        h, s, v = cv2.split(cv2.cvtColor(frame[y:b, x:a], cv2.COLOR_BGR2HSV))
        mask = (s >= r.saturation) & (v >= r.brightness)

        def score(bands):
            return sum(np.mean(mask & (h >= lo) & (h <= hi)) for lo, hi in bands)

        self.ratios.append(score(r.red) - score(r.green))
        ratio = np.mean(self.ratios)
        return (
            "RED"
            if ratio >= r.signal_ratio
            else "GREEN"
            if ratio <= -r.signal_ratio
            else "UNKNOWN"
        ), None

    def step(self, frame, now):
        state, since = self.read(frame, now)
        if state != self.state or (since is not None and since > self.since + 1e-7):
            self.cycle += int(state == "RED")
            self.state = state
            self.since = now if since is None else since


def wrong(points, lane, r):
    if len(points) < r.frames:
        return False
    dx, dy = (points[-1][i] - points[0][i] for i in range(2))
    # Sum of consecutive displacements divided by N-1 has the same direction.
    return (
        hypot(dx, dy) >= r.displacement
        and (dx * lane[0] + dy * lane[1]) / (hypot(dx, dy) * hypot(*lane)) < r.cosine
    )


class RulesEngine:
    def __init__(self, c, shape):
        self.c = c
        self.r = r = c.rules
        self.signal = Signal(r)
        self.stop = Crossing(pixels(r.stop, shape), c.margin)
        self.road, self.zebra, self.parking = [
            np.int32(pixels(p, shape)) for p in (r.road, r.crosswalk, r.no_parking)
        ]
        self.timers: dict = {}
        self.sent: dict = {}
        self.cycles: dict = {}
        self.paths: dict = {}
        self.first: dict = {}
        self.last: dict = {}

    def update(self, frame, tracks, stats, now):
        self.signal.step(frame, now)
        r = self.r
        events = []
        for k in list(self.last):
            if now - self.last[k] > self.c.zone.stale:
                for store in (self.first, self.last, self.paths, self.stop.last):
                    store.pop(k, None)
                for item in [a for a in self.timers if a[0] == k]:
                    del self.timers[item]
        for t in tracks:
            k, p = t.id, t.foot
            self.last[k] = now

            def flag(kind, condition, duration=0):
                key = (k, kind)
                if not condition:
                    self.timers.pop(key, None)
                    return
                if now - self.timers.setdefault(key, now) < duration:
                    return
                if key in self.sent and now - self.sent[key] < self.c.cooldown:
                    return
                self.sent[key] = now
                events.append((kind, t))

            road = contains(self.road, p)
            zebra = contains(self.zebra, p)
            if t.label == "person":
                flag("jaywalking", road and not zebra, r.jaywalk_s)
                continue
            if t.label == "motorcycle":
                for violation in ("no_helmet", "triple_riding"):
                    flag(
                        violation,
                        violation in stats.get("riders", {}).get(k, set()),
                        self.c.riders.persistence,
                    )
            v = stats["speeds"][k]
            still = v is not None and v <= r.stopped_kmh
            flag("overspeed", v is not None and v > r.limit_kmh)
            flag("illegal_parking", still and contains(self.parking, p), r.parking_s)
            flag("zebra_blocking", still and zebra, r.blocked_s)
            edge = self.stop
            near = abs(edge.side(p)) <= r.stop_band and max(
                dist(p, edge.a), dist(p, edge.b)
            ) <= hypot(dist(edge.a, edge.b), r.stop_band)
            flag("stop_blocking", still and near, r.blocked_s)
            s = self.signal
            if (
                edge.step(k, p) == r.crossing
                and s.state == "RED"
                and now - s.since >= r.grace
                and self.cycles.get(k) != s.cycle
            ):
                self.cycles[k] = s.cycle
                flag("red_light", True)
            path = self.paths.setdefault(k, deque(maxlen=r.frames))
            path.append(p)
            age = now - self.first.setdefault(k, now)
            flag("wrong_way", road and age >= r.min_age and wrong(path, r.lane, r))
        return events

    def draw(self, frame):
        color = {
            "RED": (65, 65, 245),
            "GREEN": (130, 210, 40),
            "UNKNOWN": (140, 140, 140),
        }[self.signal.state]
        cv2.line(frame, self.stop.a, self.stop.b, color, 2)
        cv2.putText(frame, self.signal.state, self.stop.a, 0, 0.46, color, 1)
