from statistics import mean

import cv2
import numpy as np

from .counter import pixels
from .speed import Speed


def contains(poly, p):
    return cv2.pointPolygonTest(poly, p, False) >= 0


def colour(frame, box, z):
    x, y, r, b = box
    dx, dy = (
        int((r - x) * (1 - z.colour_crop) / 2),
        int((b - y) * (1 - z.colour_crop) / 2),
    )
    crop = frame[y + dy : b - dy, x + dx : r - dx]
    if not crop.size:
        return "unknown"
    h, s, v = np.median(cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3), axis=0)
    if v < z.dark:
        return "black"
    if s < z.neutral:
        return "white" if v >= z.bright else "grey"
    return next(
        name.split("_")[0]
        for name, end in sorted(z.hues.items(), key=lambda kv: kv[1])
        if h < end
    )


class Zones:
    def __init__(self, z, shape):
        self.z = z
        self.poly = np.int32(pixels(z.area, shape))
        self.speed = Speed(z, shape)
        self.entered: dict = {}
        self.last: dict = {}

    def update(self, frame, tracks, now):
        z = self.z
        speeds = {}
        colours = {}
        dwell = {}
        for t in tracks:
            if t.label == "person":
                continue
            k = t.id
            self.last[k] = now
            colours[k] = colour(frame, t.box, z)
            speeds[k] = self.speed.step(k, t.foot, now)
            if contains(self.poly, t.foot):
                dwell[k] = now - self.entered.setdefault(k, now)
            else:
                self.entered.pop(k, None)
        for key in list(self.last):
            if now - self.last[key] > z.stale:
                self.entered.pop(key, None)
                self.speed.history.pop(key, None)
                del self.last[key]
        values = [speeds[k] for k in dwell if speeds[k] is not None]
        avg = mean(values) if values else None
        queue = sum(v <= z.queue_kmh for v in values) if values else None
        ratio = len(dwell) / z.capacity
        level = int(ratio >= z.medium) + int(ratio >= z.high)
        if avg is not None and avg < z.slow_kmh:
            level = min(2, level + 1)
        return dict(
            vehicles=len(colours),
            people=len(tracks) - len(colours),
            dwell=dwell,
            speeds=speeds,
            colours=colours,
            average=avg,
            queue=queue,
            congestion=["Low", "Medium", "High"][level],
        )

    def draw(self, frame, stats):
        cv2.polylines(frame, [self.poly], True, (157, 138, 90), 1)
        cv2.putText(
            frame,
            f"Zone {len(stats['dwell'])} / {self.z.capacity}   {stats['congestion']}",
            (14, frame.shape[0] - 16),
            0,
            0.55,
            (255, 255, 255),
            2,
        )
