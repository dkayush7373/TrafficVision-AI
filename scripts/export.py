import argparse

from src.config import load
from src.detector import download


def main():
    from ultralytics import YOLO

    parser = argparse.ArgumentParser()
    parser.add_argument("format", choices=["onnx", "openvino"])
    args = parser.parse_args()
    c = load()
    download(c.weights, c.weights_url, c.weights_digest)
    print(
        YOLO(str(c.weights)).export(
            format=args.format,
            imgsz=c.size,
            device="cpu",
            **({"simplify": False} if args.format == "onnx" else {}),
        )
    )


if __name__ == "__main__":
    main()
