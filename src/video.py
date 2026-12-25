import shutil
import subprocess
from pathlib import Path
from time import perf_counter

import cv2

from .counter import CounterLine
from .detector import Detector, draw
from .enhance import Enhance, obscure
from .evidence import Recorder
from .ocr import PlateReader
from .riders import Riders
from .violations import RulesEngine
from .zones import Zones


def encode(path):
    if shutil.which("ffmpeg"):
        temp = path.with_suffix(".h264.mp4")
        if (
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(path),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(temp),
                ],
                check=False,
            ).returncode
            == 0
        ):
            temp.replace(path)
            return
    print("Keeping mp4v video")


def process(c, source, seconds=None):
    live = isinstance(source, int) or "://" in str(source)
    name = "camera stream" if live else source
    cap = cv2.VideoCapture(source)
    writer = None
    recorder = None
    n = 0
    try:
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(f"Cannot decode {name}")
        fps = cap.get(cv2.CAP_PROP_FPS) or c.fallback_fps
        expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if not live else 0
        detector = Detector(c, fps)
        line = CounterLine(c, frame.shape)
        zones = Zones(c.zone, frame.shape)
        if not live and Path(source).resolve() == c.output.resolve():
            raise ValueError("output must differ from input")
        c.output.parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(
            str(c.output), cv2.VideoWriter.fourcc(*"mp4v"), fps, frame.shape[1::-1]
        )
        if not writer.isOpened():
            raise RuntimeError(f"Cannot write {c.output}")
        rules = RulesEngine(c, frame.shape)
        enhance = Enhance(c.image)
        riders = Riders(c.riders) if c.riders.enabled else None
        reader = PlateReader(c.plates) if c.plates.enabled else None
        recorder = Recorder(c, fps, encode)
        start = perf_counter()
        while ok:
            now = perf_counter() - start if live else n / fps
            if seconds and now >= seconds:
                break
            frame = enhance.apply(frame)
            tracks = detector(frame)
            stats = zones.update(frame, tracks, now)
            if riders:
                stats["riders"] = riders.flags(frame, tracks)
            events = rules.update(frame, tracks, stats, now)
            stats["plates"] = {}
            if reader:
                for _, track in events:
                    if track.label != "person" and track.id not in stats["plates"]:
                        stats["plates"][track.id] = reader.scan(frame, track)
            frame = obscure(frame, tracks, c.image)
            rules.draw(frame)
            zones.draw(frame, stats)
            line.update(frame, tracks)
            draw(frame, tracks, c, stats)
            n += 1
            rate = n / (perf_counter() - start)
            cv2.putText(
                frame,
                f"{rate:.1f} FPS",
                (14, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2,
            )
            if events:
                cv2.putText(
                    frame,
                    events[0][0].replace("_", " ").upper(),
                    (frame.shape[1] // 2, 24),
                    0,
                    0.6,
                    (80, 170, 255),
                    2,
                )
            writer.write(frame)
            recorder.update(frame, events, stats, now, line.counts)
            yield dict(
                violations=recorder.total,
                signal=rules.signal.state,
                stats=stats,
                counts=line.counts.copy(),
                frame=frame,
                tracks=tracks,
                fps=rate,
                time=now,
            )
            ok, frame = cap.read()
        if not ok and (live or n < expected):
            raise RuntimeError(f"Unexpected end of {name}")
    finally:
        cap.release()
        if recorder:
            recorder.close()
        if writer is not None:
            writer.release()
            if n:
                encode(c.output)
