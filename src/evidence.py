from collections import Counter, deque
from uuid import uuid4

import cv2

from .database import Database


class Recorder:
    def __init__(self, c, fps, encode):
        self.c = c
        self.db = Database(c)
        self.encode = encode
        self.fps = fps
        self.ring: deque = deque()
        self.active: dict = {}
        self.previous: Counter = Counter()
        self.total = 0

    def finish(self, path):
        _, writer = self.active.pop(path)
        writer.release()
        self.encode(path)

    def update(self, frame, events, stats, now, counts):
        if counts != self.previous:
            self.db.count(counts, self.previous)
            self.previous = counts.copy()
        half = self.c.clip_seconds / 2
        while self.ring and self.ring[0][0] <= now - half:
            self.ring.popleft()
        for path, (end, writer) in list(self.active.items()):
            if now >= end:
                self.finish(path)
            else:
                writer.write(frame)
        for kind, t in events:
            stem = uuid4().hex
            image = stem + ".jpg"
            clip = stem + ".mp4"
            path = self.c.evidence / clip
            if not cv2.imwrite(str(self.c.evidence / image), frame):
                raise RuntimeError(f"Cannot save {image}")
            writer = cv2.VideoWriter(
                str(path), cv2.VideoWriter.fourcc(*"mp4v"), self.fps, frame.shape[1::-1]
            )
            if not writer.isOpened():
                raise RuntimeError(f"Cannot write {path}")
            self.active[path] = (now + half, writer)
            for _, prior in self.ring:
                writer.write(prior)
            writer.write(frame)
            self.db.log(
                kind,
                t,
                stats,
                image,
                clip,
                now,
                *stats.get("plates", {}).get(t.id, (None, None)),
            )
            self.total += 1
        self.ring.append((now, frame.copy()))

    def close(self):
        self.db.db.close()
        for path in list(self.active):
            self.finish(path)
