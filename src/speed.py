from collections import deque
from math import dist
from statistics import median

import cv2
import numpy as np

from .counter import pixels


class Speed:
    def __init__(self, z, shape):
        self.z = z
        self.history: dict = {}
        if z.calibration:
            c = z.calibration
            self.poly = np.float32(pixels(c.corners, shape))
            if not cv2.isContourConvex(self.poly):
                raise ValueError(
                    "zone.calibration.corners must form a convex quadrilateral"
                )
            self.matrix = cv2.getPerspectiveTransform(
                self.poly,
                np.float32(
                    [[0, 0], [c.width_m, 0], [c.width_m, c.length_m], [0, c.length_m]]
                ),
            )

    def step(self, key, point, now):
        if not self.z.calibration or cv2.pointPolygonTest(self.poly, point, False) < 0:
            self.history.pop(key, None)
            return None
        p = cv2.perspectiveTransform(np.float32([[point]]), self.matrix)[0, 0]
        points, values = self.history.setdefault(
            key, (deque(), deque(maxlen=self.z.smoothing))
        )
        if points and now - points[-1][0] > self.z.stale:
            points.clear()
            values.clear()
        points.append((now, p))
        while len(points) > 1 and now - points[1][0] >= self.z.window:
            points.popleft()
        dt = now - points[0][0]
        if dt >= self.z.window:
            values.append(dist(points[0][1], p) * 3.6 / dt)
            return median(values)
        return None
