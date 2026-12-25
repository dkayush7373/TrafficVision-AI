import argparse

from src.config import load
from src.detector import download
from src.video import process


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source")
    p.add_argument("--sample", action="store_true")
    p.add_argument("--seconds", type=float)
    args = p.parse_args()
    if args.seconds is not None and args.seconds <= 0:
        p.error("--seconds must be positive")
    c = load()
    if args.sample:
        from pathlib import Path

        download(Path(c.source), c.sample_url, c.sample_digest)
    source = args.source or c.source
    if str(source).isdigit():
        source = int(source)
    total = 0
    for n, state in enumerate(process(c, source, args.seconds), 1):
        total += len(state["tracks"])
    print(state["counts"])
    print(f"{n} frames, {total} observations, {state['fps']:.1f} FPS, {c.output}")


if __name__ == "__main__":
    main()
