from src.access import role
from src.cameras import settings
from src.config import Camera, load


def test_tokens(monkeypatch):
    monkeypatch.setenv("VIEWER_TOKEN", "local-test")
    monkeypatch.setenv("REVIEWER_TOKEN", "review-test")
    assert role("local-test") == "viewer"
    assert role("review-test") == "reviewer"
    assert not role("") and not role("invalid")


def test_separate_camera_output():
    c = load()
    c.cameras["a"] = Camera(
        name="test", lat=0, lon=0, source_env_key="CAM", profile=None
    )
    assert settings(c, "a").output != c.output
