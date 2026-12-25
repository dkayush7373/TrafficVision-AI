from pathlib import Path
from typing import Annotated, Literal

import yaml
from dotenv import load_dotenv
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    model_validator,
)

Ratio = Annotated[float, Field(ge=0, le=1)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Point = tuple[Ratio, Ratio]
Line = tuple[Point, Point]


def polygon(points: list[Point]) -> list[Point]:
    if len(set(points)) != len(points) or not sum(
        x * b - y * a for (x, y), (a, b) in zip(points, points[1:] + points[:1])
    ):
        raise ValueError("polygon requires distinct vertices and non-zero area")
    return points


Polygon = Annotated[list[Point], Field(min_length=3), AfterValidator(polygon)]


class Calibration(Schema):
    corners: tuple[Point, Point, Point, Point]
    width_m: PositiveFloat
    length_m: PositiveFloat


class Zone(Schema):
    area: Polygon
    capacity: PositiveInt
    medium: Ratio
    high: Ratio
    slow_kmh: PositiveFloat
    queue_kmh: PositiveFloat
    calibration: Calibration | None
    window: Annotated[float, Field(ge=0.5)]
    smoothing: PositiveInt
    stale: PositiveFloat
    colour_crop: Ratio
    dark: PositiveInt
    bright: PositiveInt
    neutral: PositiveInt
    hues: dict[str, PositiveInt]

    @model_validator(mode="after")
    def validate_order(self):
        if (
            self.medium >= self.high
            or self.dark >= self.bright
            or not self.hues
            or max(self.hues.values()) < 180
        ):
            raise ValueError("zone thresholds or hues invalid")
        return self


class Rules(Schema):
    road: Polygon
    crosswalk: Polygon
    no_parking: Polygon
    stop: Line
    stop_band: PositiveFloat
    crossing: Literal["in", "out"]
    lane: tuple[float, float]
    min_age: PositiveFloat
    frames: Annotated[int, Field(ge=2)]
    displacement: PositiveFloat
    cosine: Annotated[float, Field(ge=-1, le=1)]
    limit_kmh: PositiveFloat
    stopped_kmh: PositiveFloat
    parking_s: PositiveFloat
    blocked_s: PositiveFloat
    jaywalk_s: PositiveFloat
    grace: Annotated[float, Field(ge=0)]
    schedule: list[tuple[Literal["RED", "GREEN"], PositiveFloat]]
    manual: Literal["RED", "GREEN", "UNKNOWN"]
    roi: Line | None
    signal_window: PositiveInt
    signal_ratio: Ratio
    red: list[tuple[int, int]]
    green: list[tuple[int, int]]
    saturation: int
    brightness: int

    @model_validator(mode="after")
    def check_geometry(self):
        if self.stop[0] == self.stop[1] or not any(self.lane):
            raise ValueError("rules.stop or rules.lane invalid")
        if self.roi and any(a >= b for a, b in zip(*self.roi)):
            raise ValueError("rules.roi must be top left then bottom right")
        return self


class Dashboard(Schema):
    webcam: int
    preview_s: PositiveFloat
    poster: Path
    update_every: PositiveInt
    thumbnails: PositiveInt
    drawing: Path
    density_bins: PositiveInt


class Demo(Schema):
    duration: PositiveFloat
    video: Path
    gif: Path
    width: PositiveInt
    gif_fps: PositiveInt
    start: PositiveFloat
    length: PositiveFloat


class Plates(Schema):
    enabled: bool
    model: Path
    watchlist: Path
    minimum: Ratio
    detection: Ratio
    scale: PositiveInt
    retry: PositiveInt
    pattern: str

    @model_validator(mode="after")
    def check_plate(self):
        import re

        re.compile(self.pattern)
        if self.enabled and not self.model.is_file():
            raise ValueError(f"plates.model missing {self.model}")
        return self


class Riders(Schema):
    enabled: bool
    model: Path
    confidence: Ratio
    containment: Ratio
    upper_extension: PositiveFloat
    minimum_people: PositiveInt
    persistence: PositiveFloat

    @model_validator(mode="after")
    def check_model(self):
        if self.enabled and not self.model.is_file():
            raise ValueError(f"riders.model missing {self.model}")
        return self


class ImageOptions(Schema):
    mode: Literal["off_mode", "night", "rain", "fog"]
    stabilize: bool
    privacy: Literal["objects", "full", "private"]
    sigma: PositiveFloat
    blur_reduction: PositiveInt
    gamma: PositiveFloat
    contrast: PositiveFloat
    rain_kernel: PositiveInt
    max_shift: PositiveFloat
    iterations: PositiveInt
    epsilon: PositiveFloat

    @model_validator(mode="after")
    def odd(self):
        if self.rain_kernel % 2 == 0:
            raise ValueError("image.rain_kernel must be odd")
        return self


class Alerts(Schema):
    telegram: bool
    email: bool
    report_hour_utc: Annotated[int, Field(ge=0, le=23)]
    retry_seconds: PositiveInt
    timeout: PositiveInt
    smtp_port: PositiveInt


class Analytics(Schema):
    interval_s: PositiveInt
    periods: PositiveInt
    green_min_s: PositiveInt
    green_max_s: PositiveInt


class Camera(Schema):
    name: str
    source_env_key: str
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    profile: Path | None


class SpeedReference(Schema):
    track_id: int
    start: float
    duration: PositiveFloat
    metres: PositiveFloat


class Evaluation(Schema):
    directory: Path
    seconds: PositiveFloat
    counts: dict[str, tuple[int, int]]
    speed_reference: SpeedReference | None
    annotations: dict[int, tuple[str, int, int, int, int]]


class Config(Schema):
    evaluation: Evaluation

    login_required: bool
    map_refresh_s: PositiveInt
    map_zoom: PositiveInt
    cameras: dict[Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]+$")], Camera]

    analytics: Analytics

    alerts: Alerts

    image: ImageOptions

    riders: Riders

    plates: Plates

    demo: Demo

    dashboard: Dashboard

    camera_id: str
    database: Path
    evidence: Path
    retention_days: PositiveInt
    clip_seconds: PositiveFloat
    cooldown: PositiveFloat
    rules: Rules

    zone: Zone

    line: Line
    margin: PositiveFloat
    activation: Ratio
    lost_frames: PositiveInt
    match_threshold: Ratio
    source: str | int
    sample_url: str
    sample_digest: str
    weights: Path
    weights_url: str
    weights_digest: str
    output: Path
    confidence: Ratio
    size: PositiveInt
    fallback_fps: PositiveFloat
    classes: dict[str, Annotated[str, Field(pattern=r"^#[\da-fA-F]{6}$")]]

    @model_validator(mode="after")
    def check(self):
        if self.line[0] == self.line[1]:
            raise ValueError("line endpoints must differ")
        for label in ("person", "car", "bus", "truck", "motorcycle", "bicycle"):
            if label not in self.classes:
                raise ValueError(f"classes.{label} is required")
        if self.analytics.green_min_s > self.analytics.green_max_s:
            raise ValueError("analytics.green_max_s must be >= green_min_s")
        if self.output.suffix.lower() != ".mp4":
            raise ValueError("output must end in .mp4")
        if self.database.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise ValueError("database requires a SQLite filename")
        return self


def load(path="config.yaml"):
    load_dotenv()
    return Config.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf8")))


def save_geometry(config, field, points, path="config.yaml"):
    data = config.model_dump(mode="json")
    target = data
    for name in field.split(".")[:-1]:
        target = target[name]
    target[field.split(".")[-1]] = points
    checked = Config.model_validate(data)
    dest = Path(path)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(
        yaml.safe_dump(checked.model_dump(mode="json"), sort_keys=False),
        encoding="utf8",
    )
    tmp.replace(dest)
