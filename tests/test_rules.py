import numpy as np

from src.config import load
from src.database import Database
from src.detector import Track
from src.evidence import Recorder
from src.violations import RulesEngine, wrong

frame = np.zeros((100, 100, 3), np.uint8)
stats = {"speeds": {1: 60}, "colours": {1: "red"}}


def car(y):
    return Track(1, "car", (20, 0, 40, y), 1)


def test_signal_and_cooldown():
    c = load()
    c.rules.schedule = [("RED", 20), ("GREEN", 2)]
    engine = RulesEngine(c, frame.shape)

    def step(y, now):
        return [kind for kind, _ in engine.update(frame, [car(y)], stats, now)]

    assert step(80, 0) == ["overspeed"]
    assert step(20, 1) == ["red_light"]
    step(80, 2)
    assert step(20, 3) == []
    assert wrong([(0, i * 4) for i in range(c.rules.frames)], (0, -1), c.rules)


def test_jaywalking():
    engine = RulesEngine(load(), frame.shape)
    t = Track(1, "person", (30, 5, 50, 60), 1)
    assert not engine.update(frame, [t], stats, 0)
    assert engine.update(frame, [t], stats, 1) == [("jaywalking", t)]


def test_park_and_block():
    c = load()
    c.rules.no_parking = c.rules.crosswalk = c.rules.road
    c.rules.parking_s = c.rules.blocked_s = 1
    engine = RulesEngine(c, frame.shape)
    for now in [0, 1]:
        events = engine.update(frame, [car(47)], {"speeds": {1: 0}}, now)
    assert {k for k, _ in events} == {
        "illegal_parking",
        "zebra_blocking",
        "stop_blocking",
    }


def test_record(tmp_path):
    c = load()
    c.database = tmp_path / "db.sqlite"
    c.evidence = tmp_path / "files"
    rec = Recorder(c, 2, lambda p: None)
    for i in range(12):
        rec.update(frame, [("overspeed", car(70))] if i == 5 else [], stats, i / 2, {})
    rec.close()
    db = Database(c)
    event = db.events()[0]
    assert event["status"] == "pending_review"
    db.review(event["id"], "approved")
    assert (c.evidence / event["clip_path"]).stat().st_size > 0
    assert "approved" in c.database.with_suffix(".csv").read_text()
    db.db.close()


def test_retention_removes_only_expired_media(tmp_path):
    from datetime import timedelta

    from src.database import utc

    c = load()
    c.database = tmp_path / "history.sqlite"
    c.evidence = tmp_path / "media"
    db = Database(c)
    for key in ["old", "new"]:
        for ext in [".jpg", ".mp4"]:
            (c.evidence / (key + ext)).touch()
        db.log("overspeed", car(47), stats, key + ".jpg", key + ".mp4", 0)
    with db.db:
        db.db.execute(
            "UPDATE violations SET ts=? WHERE image_path=?",
            ((utc() - timedelta(days=c.retention_days + 1)).isoformat(), "old.jpg"),
        )
    db.expire()
    assert {p.name for p in c.evidence.iterdir()} == {"new.jpg", "new.mp4"}
    assert len(db.events()) == 1
    db.db.close()


def test_signal_priority_and_hsv():
    from src.violations import Signal

    r = load().rules
    r.roi = ((0, 0), (1, 1))
    lamp = Signal(r)
    red = frame.copy()
    red[:, :, 2] = 255
    lamp.step(red, 0)
    assert lamp.state == "RED"
    r.manual = "GREEN"
    lamp.step(red, 1)
    assert lamp.state == "GREEN"
    r.schedule = [("RED", 2), ("GREEN", 2)]
    lamp.step(red, 4)
    assert lamp.state == "RED" and lamp.since == 4
