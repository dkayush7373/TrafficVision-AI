"""Small clip check. Keep hand labels independent of the detector."""

from pathlib import Path
from statistics import mean

import cv2
import yaml

from src.config import load
from src.detector import download
from src.video import process


def speed_error(reference, samples):
    return abs(mean(samples) - 3.6 * reference.metres / reference.duration)


def main():
    from ultralytics import YOLO

    c = load()
    e = c.evaluation
    download(Path(c.source), c.sample_url, c.sample_digest)
    download(c.weights, c.weights_url, c.weights_digest)
    model = YOLO(str(c.weights))
    ids = {v: k for k, v in model.names.items()}
    dst = e.directory.resolve()
    images = dst / "images"
    labels = dst / "labels"
    for folder in [images, labels]:
        folder.mkdir(exist_ok=True, parents=True)
    cap = cv2.VideoCapture(c.source)
    manifest = []
    for number, (label, x, y, a, b) in e.annotations.items():
        cap.set(cv2.CAP_PROP_POS_FRAMES, number)
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(f"Cannot read frame {number} from {c.source}")
        h, w = frame.shape[:2]
        path = images / f"{number}.jpg"
        manifest.append(str(path))
        cv2.imwrite(str(path), frame)
        (labels / f"{number}.txt").write_text(
            f"{ids[label]} {(x + a) / (2 * w)} {(y + b) / (2 * h)} {(a - x) / w} {(b - y) / h}\n"
        )
    cap.release()
    (dst / "frames.txt").write_text("\n".join(manifest))
    spec = dst / "sample.yaml"
    spec.write_text(
        yaml.safe_dump(
            dict(path=str(dst), train="frames.txt", val="frames.txt", names=model.names)
        )
    )
    metrics = model.val(
        data=str(spec),
        imgsz=c.size,
        workers=0,
        device="cpu",
        plots=False,
        project=str(dst),
        name="metrics",
        exist_ok=True,
    )
    print(f"mAP50-95 {metrics.box.map:.4f}, mAP50 {metrics.box.map50:.4f}")
    r = e.speed_reference
    samples = []
    for state in process(c, c.source, e.seconds):
        if r and r.start <= state["time"] <= r.start + r.duration:
            speed = state["stats"]["speeds"].get(r.track_id)
            if speed is not None:
                samples.append(speed)
    actual = state["counts"]
    expected = {
        (label, direction): v
        for label, pair in e.counts.items()
        for direction, v in zip(["in", "out"], pair)
    }
    print("Observed", actual, "manual", expected)
    print(
        "Absolute crossing error",
        sum(abs(expected.get(k, 0) - actual[k]) for k in set(expected) | set(actual)),
    )
    print(
        "Speed MAE (km/h)",
        speed_error(r, samples)
        if samples and r
        else "UNVERIFIED - no measured reference or track samples",
    )


if __name__ == "__main__":
    main()
