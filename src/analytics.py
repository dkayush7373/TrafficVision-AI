from collections import Counter
from statistics import mean

import numpy as np


class Session:
    def __init__(self, c):
        self.c = c.analytics
        n = c.dashboard.density_bins
        self.density = np.zeros((n, n))
        self.speed = np.zeros_like(self.density)
        self.samples = np.zeros_like(self.density)
        self.bins = [0]
        self.total = 0

    def add(self, f):
        h, w = f["frame"].shape[:2]
        n = len(self.density)
        for t in f["tracks"]:
            x, y = t.foot
            cell = (min(n - 1, int(y * n / h)), min(n - 1, int(x * n / w)))
            self.density[cell] += 1
            speed = f["stats"]["speeds"].get(t.id)
            if speed is not None:
                self.speed[cell] += speed
                self.samples[cell] += 1
        index = int(f["time"] // self.c.interval_s)
        while len(self.bins) <= index:
            self.bins.append(0)
        total = sum(f["counts"].values())
        self.bins[index] += total - self.total
        self.total = total

    def speeds(self):
        return np.divide(
            self.speed,
            self.samples,
            out=np.full_like(self.speed, np.nan),
            where=self.samples > 0,
        )

    def forecast(self):
        if len(self.bins) > self.c.periods:
            return mean(self.bins[-self.c.periods - 1 : -1])
        return None

    def green(self, occupied, capacity):
        share = min(1, occupied / capacity)
        return round(
            self.c.green_min_s + share * (self.c.green_max_s - self.c.green_min_s)
        )


def summary(counts, events):
    hours: Counter = Counter()
    for r in counts:
        hours[r["ts"][11:13]] += r["in_count"] + r["out_count"]
    return hours.most_common(1), Counter(
        r["camera_id"] for r in events if r["status"] != "rejected"
    ).most_common()
