"""Run the real sample, then export an intentionally obscured public preview."""

import shutil
import subprocess
from pathlib import Path

from src.config import load
from src.detector import download
from src.video import process


def main():
    c = load()
    c.image.privacy = "full"
    download(Path(c.source), c.sample_url, c.sample_digest)
    for state in process(c, c.source, c.demo.duration):
        pass
    print(state["counts"])
    poster = c.dashboard.poster
    poster.parent.mkdir(parents=True, exist_ok=True)
    import cv2

    preview = cv2.VideoCapture(str(c.output))
    preview.set(cv2.CAP_PROP_POS_MSEC, c.dashboard.preview_s * 1000)
    ok, image = preview.read()
    preview.release()
    if ok:
        cv2.imwrite(str(poster), image)
    if not shutil.which("ffmpeg"):
        print("Install FFmpeg for the public preview")
        return
    for path in (c.demo.video, c.demo.gif):
        path.parent.mkdir(parents=True, exist_ok=True)
        vf = f"scale={c.demo.width}:-2"
        if path == c.demo.gif:
            vf += f",fps={c.demo.gif_fps}"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(c.demo.start if path == c.demo.gif else 0),
                "-i",
                str(c.output),
                "-t",
                str(c.demo.length if path == c.demo.gif else c.demo.duration),
                "-vf",
                vf,
                str(path),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
