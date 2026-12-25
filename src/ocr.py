import re

import cv2


def normalize(value):
    return "".join(value.upper().split())


def watchlisted(plate, c):
    if not plate or plate == "UNREADABLE" or not c.watchlist.is_file():
        return False
    return normalize(plate) in {
        normalize(v) for v in c.watchlist.read_text().splitlines()
    }


def read_plate(c, reader, crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    best = 0.0
    for scale in [c.scale, c.retry]:
        larger = cv2.resize(
            gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
        )
        binary = cv2.threshold(larger, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        for _, value, score in reader.readtext(binary, detail=1):
            best = max(best, float(score))
            value = normalize(value)
            if score >= c.minimum and re.fullmatch(c.pattern, value):
                return value, float(score)
    return "UNREADABLE", best


class PlateReader:
    def __init__(self, c):
        import easyocr
        from ultralytics import YOLO

        self.c = c
        self.detector = YOLO(str(c.model))
        self.reader = easyocr.Reader(["en"], gpu=False)

    def scan(self, frame, t):
        x, y, a, b = t.box
        vehicle = frame[y:b, x:a]
        boxes = self.detector.predict(vehicle, conf=self.c.detection, verbose=False)[
            0
        ].boxes
        if len(boxes) != 1:
            return "UNREADABLE", 0.0
        left, u, r, d = map(int, boxes.xyxy[0].tolist())
        crop = vehicle[u:d, left:r]
        if not crop.size:
            return "UNREADABLE", 0.0
        return read_plate(self.c, self.reader, crop)
