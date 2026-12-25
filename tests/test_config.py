import pytest

from src.config import Config, load
from src.video import process


def test_missing():
    d = load().model_dump()
    del d["size"]
    with pytest.raises(ValueError, match="size"):
        Config.model_validate(d)


def test_bad_input():
    with pytest.raises(RuntimeError, match="missing.mp4"):
        next(process(load(), "missing.mp4"))


def test_bad_zone():
    d = load().model_dump()
    d["rules"]["road"] = [[0, 0], [0, 0], [1, 1]]
    with pytest.raises(ValueError, match="road"):
        Config.model_validate(d)
