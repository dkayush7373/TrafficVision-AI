import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.request import urlopen

import cv2


def download(path: Path, url, digest):
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urlopen(url, timeout=60) as res:
            data = res.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Digest mismatch")
        path.write_bytes(data)
    except Exception as e:
        raise RuntimeError(f"Download manually from {url} to {path}") from e


@dataclass
class Track:
    id: int
    label: str
    box: tuple[int, ...]
    confidence: float

    @property
    def foot(self):
        return ((self.box[0] + self.box[2]) / 2, self.box[3])


class Detector:
    def __init__(self, c, fps):
        import torch
        from ultralytics import YOLO

        download(c.weights, c.weights_url, c.weights_digest)
        self.model = YOLO(str(c.weights))
        self.device = 0 if torch.cuda.is_available() else "cpu"
        if self.device == "cpu":
            print("Using CPU (no CUDA device)")
        self.ids = [k for k, v in self.model.names.items() if v in c.classes]
        if len(self.ids) != len(c.classes):
            raise ValueError("classes do not match model")
        self.c = c
        import supervision as sv

        self.tracker = sv.ByteTrack(
            track_activation_threshold=c.activation,
            lost_track_buffer=c.lost_frames,
            minimum_matching_threshold=c.match_threshold,
            frame_rate=round(fps),
        )

    def __call__(self, frame):
        result = self.model.predict(
            frame,
            conf=self.c.confidence,
            imgsz=self.c.size,
            classes=self.ids,
            device=self.device,
            verbose=False,
        )[0]
        import supervision as sv

        items = self.tracker.update_with_detections(
            sv.Detections.from_ultralytics(result)
        )
        return [
            Track(int(tid), result.names[int(cls)], tuple(map(int, box)), float(conf))
            for box, _, conf, cls, tid, _ in items
            if tid is not None and conf is not None and cls is not None
        ]


def bgr(color):
    return tuple(bytes.fromhex(color[1:])[::-1])


def draw(frame, tracks, c, stats):
    for t in tracks:
        x, y, r, b = t.box
        color = bgr(c.classes[t.label])
        cv2.rectangle(frame, (x, y), (r, b), color, 2)
        text = f"#{t.id} {t.label} {t.confidence:.2f}"
        v = stats["speeds"].get(t.id)
        if v is not None:
            text += f"  {v:.1f} km/h"
        width = cv2.getTextSize(text, 0, 0.48, 1)[0][0] + 12
        left = max(0, min(x, frame.shape[1] - width))
        top = max(0, y - 23)
        cv2.rectangle(frame, (left, top), (left + width, top + 22), color, -1)
        cv2.putText(
            frame, text, (left + 6, top + 16), 0, 0.48, (20, 18, 15), 1, cv2.LINE_AA
        )
        cv2.circle(frame, tuple(map(int, t.foot)), 4, color, -1)
