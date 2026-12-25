import base64
import os
from contextlib import closing
from pathlib import Path

import cv2
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from src.access import role
from src.analytics import Session, summary
from src.cameras import locations
from src.config import load, save_geometry
from src.database import Database, csv_text
from src.detector import download
from src.enhance import obscure
from src.ocr import watchlisted
from src.reports import challan, report
from src.video import process

st.set_page_config(page_title="TrafficVision · Control Desk", layout="wide")

THEMES = {
    "light": {
        "bg": "#F4F2ED",
        "surface": "#FFFFFF",
        "surface_alt": "#FAF9F6",
        "ink": "#1C2126",
        "muted": "#5C6470",
        "border": "#DFDCD4",
        "border_strong": "#C8C3B8",
        "accent": "#C84B11",
        "accent_hover": "#A93E0D",
        "accent_soft": "#FBEDE6",
        "accent_ink": "#FFFFFF",
        "ok": "#157A4C",
        "ok_soft": "#E8F5EE",
        "warn": "#B45309",
        "warn_soft": "#FEF3E2",
        "danger": "#B42318",
        "danger_soft": "#FDECEC",
        "grid": "#ECEAE4",
    },
    "dark": {
        "bg": "#141517",
        "surface": "#1C1E21",
        "surface_alt": "#23262A",
        "ink": "#ECEAE4",
        "muted": "#9EA4AE",
        "border": "#2D3035",
        "border_strong": "#3C4047",
        "accent": "#E0642B",
        "accent_hover": "#EB7640",
        "accent_soft": "#2F2018",
        "accent_ink": "#141517",
        "ok": "#34B374",
        "ok_soft": "#172A21",
        "warn": "#E0A038",
        "warn_soft": "#2D2516",
        "danger": "#E55A4F",
        "danger_soft": "#2F1B1A",
        "grid": "#2A2D32",
    },
}
CLASS_PALETTE = {
    "car": "#C84B11",
    "bus": "#1E5AA8",
    "truck": "#6B5B45",
    "motorcycle": "#B45309",
    "bicycle": "#157A4C",
    "person": "#475467",
}
FONT_SANS = '"IBM Plex Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
FONT_MONO = '"IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace'


def class_color(label, fallback=None):
    return CLASS_PALETTE.get(label, fallback or c.classes.get(label, "#5C6470"))


def signal_badge(state, palette):
    key = (state or "UNKNOWN").upper()
    if key == "GREEN":
        fg, bg_c = palette["ok"], palette["ok_soft"]
    elif key == "RED":
        fg, bg_c = palette["danger"], palette["danger_soft"]
    else:
        fg, bg_c = palette["muted"], palette["surface_alt"]
    return (
        f'<span class="tv-pill" style="color:{fg};background:{bg_c};'
        f'border-color:{fg}33">'
        f'<span class="tv-dot" style="background:{fg}"></span>{key}</span>'
    )
try:
    config = load()
except Exception as error:
    st.error(str(error))
    st.stop()
c = config.model_copy(deep=True)
ss = st.session_state
st.sidebar.markdown("## ◫　Traffic AI")
who = "reviewer"
if config.login_required:
    who = role(st.sidebar.text_input("Access token", type="password"))
    if who is None:
        st.info("Enter a viewer or reviewer token.")
        st.stop()
can_review = who == "reviewer"
st.sidebar.caption("CAMERA SETTINGS")
dark = st.sidebar.toggle("Dark console", value=False)
t = THEMES["dark" if dark else "light"]
bg, surface, ink, border = t["bg"], t["surface"], t["ink"], t["border"]
st.markdown(
    f"""<style>
.stApp,header[data-testid=stHeader]{{background:{bg};color:{ink}}}
[data-testid=stSidebar],div[data-testid=stMetric],div[data-testid=stVerticalBlockBorderWrapper]{{background:{surface};color:{ink};border:1px solid {border};border-radius:16px}}
[data-testid=stMetric]{{padding:16px 18px}}
[data-testid=stMetricValue]{{font-weight:650;letter-spacing:-.04em}}
[data-testid=stMetricLabel] p, [data-testid=stCaptionContainer] p{{color:{t["muted"]}}}
h1,h2,h3,h4,label p,[role=tab] p{{color:{ink}!important}}
div.stMainBlockContainer{{max-width:1470px;padding-top:3rem}}
[data-testid=stHeader]{{height:2.5rem}}
[data-testid=stSidebarUserContent]{{padding-top:2rem}}
[data-testid=stAppDeployButton]{{display:none}}
[data-testid=stMetric]{{border-top:2px solid {t["accent"]}}}
[data-testid=stMetricValue], [data-testid=stSidebar] label p{{color:{ink}!important}}
[data-testid=stImage] img,video{{border-radius:14px}}
.stButton button[kind=primary]{{color:#06151c;font-weight:650}}
</style>""",
    unsafe_allow_html=True,
)
source_type = st.sidebar.radio(
    "Input", ["Sample", "Video file", "Webcam", "RTSP"] if can_review else ["Sample"]
)
source = c.source
if source_type == "Video file":
    source = st.sidebar.text_input("Local video path")
if source_type == "Webcam":
    source = st.sidebar.number_input("Device", 0, value=c.dashboard.webcam)
if source_type == "RTSP":
    source = os.getenv("RTSP_URL", "")
modes = ["off_mode", "night", "rain", "fog"]
c.image.mode = st.sidebar.selectbox(
    "Enhancement",
    modes,
    index=modes.index(c.image.mode),
    format_func=lambda s: s.split("_")[0].title(),
)
c.image.stabilize = st.sidebar.toggle("Stabilize", c.image.stabilize)
privacy = ["objects", "full", "private"]
c.image.privacy = st.sidebar.selectbox(
    "Blur mode",
    privacy,
    index=privacy.index(c.image.privacy),
    help="Full for public demos. Objects can miss detections. Private leaves images unblurred.",
)
c.confidence = st.sidebar.slider("Confidence", 0.0, 1.0, c.confidence)
if not c.rules.schedule:
    choices = ["UNKNOWN", "RED", "GREEN"]
    c.rules.manual = st.sidebar.selectbox(
        "Signal override",
        choices,
        index=choices.index(c.rules.manual),
        help="UNKNOWN uses the configured colour region when available.",
    )
else:
    st.sidebar.caption("Signal schedule active")
st.sidebar.divider()
start = st.sidebar.button(
    "Start monitoring", disabled=not can_review, type="primary", width="stretch"
)
st.sidebar.button("Stop", width="stretch")
st.sidebar.caption("Educational demo · Review every flag")
if not c.zone.calibration:
    st.sidebar.info(
        "Set measured road dimensions in config.yaml to enable speed and queue estimates."
    )
st.caption("OPERATIONS   /   " + c.camera_id.upper())
st.title("Traffic monitor")
metrics = [col.empty() for col in st.columns(5)]
main, side = st.columns([3, 1])
video = main.empty()
caption = main.empty()
with side:
    st.subheader("Crossings")
    tally = st.empty()
    detail = st.empty()
    status = st.empty()


def show(f):
    a = f["stats"]
    speed = "—" if a["average"] is None else f"{a['average']:.1f}"
    for slot, title, value in zip(
        metrics,
        ["Vehicles", "Pedestrians", "Flags", "Avg km/h", "Congestion"],
        [a["vehicles"], a["people"], f["violations"], speed, a["congestion"]],
    ):
        slot.metric(title, value)
    video.image(f["frame"], channels="BGR", width="stretch")
    caption.caption(
        f"{f['time']:.1f} s　 /　 {f['fps']:.1f} FPS　 /　 Signal {f['signal']}"
    )
    counts = f["counts"]
    tally.markdown(
        "\n\n".join(
            f'<span style="color:{color}">●</span>　{label.title()}　 **{counts[label, "in"]}** in　 **{counts[label, "out"]}** out'
            for label, color in c.classes.items()
        ),
        unsafe_allow_html=True,
    )
    dwell = max(a["dwell"].values(), default=0)
    detail.caption(
        f"Queue  {a['queue'] if a['queue'] is not None else '—'}  ·  Longest dwell  {dwell:.1f} s"
    )


def still():
    if source == "" or (
        isinstance(source, str) and not Path(source).is_file() and "://" not in source
    ):
        return None
    cap = cv2.VideoCapture(source)
    try:
        if source_type == "Sample":
            cap.set(cv2.CAP_PROP_POS_MSEC, c.dashboard.preview_s * 1000)
        ok, img = cap.read()
        if ok and c.image.privacy != "private":
            return obscure(img, [], c.image.model_copy(update={"privacy": "full"}))
        return img
    finally:
        cap.release()


if ss.get("input") != (str(source), c.image.privacy):
    ss.input = (str(source), c.image.privacy)
    for key in ["last", "analysis", "still"]:
        ss.pop(key, None)
if start:
    status.info("Loading detector…")
    try:
        if source_type == "Sample":
            download(Path(source), c.sample_url, c.sample_digest)
        if source == "":
            raise ValueError("Choose a local file or set RTSP_URL in .env.")
        ss.analysis = Session(c)
        with closing(process(c, source)) as stream:
            for index, f in enumerate(stream):
                ss.last = f
                ss.analysis.add(f)
                if index % c.dashboard.update_every == 0:
                    status.success("Monitoring")
                    show(f)
        status.success("Complete")
    except Exception as error:
        status.error(str(error))
if "last" in ss:
    show(ss.last)
else:
    for slot, title in zip(
        metrics, ["Vehicles", "Pedestrians", "Flags", "Avg km/h", "Congestion"]
    ):
        slot.metric(title, "—")
    if source_type in ("Sample", "Video file") and ss.get("still") is None:
        ss.still = still()
    if source_type == "Sample" and c.dashboard.poster.is_file():
        video.image(str(c.dashboard.poster), width="stretch")
        caption.caption("Sample preview  ·  Start monitoring to process the video")
    elif ss.get("still") is not None:
        video.image(ss.still, channels="BGR", width="stretch")
    else:
        video.info(
            "Start monitoring to load a frame. The sample downloads on first use."
        )
    tally.markdown(
        "\n\n".join(
            f'<span style="color:{color}">●</span>　{label.title()}　 — in　 — out'
            for label, color in c.classes.items()
        ),
        unsafe_allow_html=True,
    )
    detail.caption("Counting starts with the camera.")

db = Database(c)
rows = db.events()
if not can_review:
    for item in rows:
        item["plate"] = None
if c.cameras:

    @st.fragment(run_every=c.map_refresh_s)
    def camera_map():
        local = Database(c)
        components.html(locations(c, local.db), height=380)
        local.db.close()

    with st.expander("Camera network"):
        camera_map()
charts, review, heat, reports, geometry = st.tabs(
    ["Charts", "Violations", "Heatmap", "Reports", "Draw zones"]
)
template = go.layout.Template(
    layout=dict(
        paper_bgcolor=surface,
        plot_bgcolor=surface,
        font=dict(color=ink, family="sans-serif"),
        colorway=list(c.classes.values()),
    )
)
with charts:
    counts = db.counts()
    if counts:
        data = (
            pd.DataFrame(counts)
            .groupby("class", as_index=False)[["in_count", "out_count"]]
            .sum()
            .melt(id_vars="class")
        )
        fig = px.bar(
            data,
            x="variable",
            y="value",
            color="class",
            color_discrete_map=c.classes,
            template=template,
            title="Recorded crossings · all sessions",
            labels={"variable": "Direction", "value": "Crossings"},
        )
        st.plotly_chart(fig, theme=None)
    else:
        st.info("No recorded crossings yet.")


def uri(frame):
    return (
        "data:image/jpeg;base64,"
        + base64.b64encode(cv2.imencode(".jpg", frame)[1]).decode()
    )


def thumb(row):
    img = cv2.imread(str(c.evidence / row["image_path"]))
    if img is None:
        return None
    return uri(
        cv2.resize(
            img,
            (
                c.dashboard.thumbnails,
                round(c.dashboard.thumbnails * img.shape[0] / img.shape[1]),
            ),
        )
    )


with review:
    a, b = st.columns(2)
    decision = a.selectbox(
        "Review status", ["All", "pending_review", "approved", "rejected"]
    )
    category = b.selectbox("Rule", ["All"] + sorted({r["type"] for r in rows}))
    selected = [
        r
        for r in rows
        if decision in ("All", r["status"]) and category in ("All", r["type"])
    ]
    if selected:
        view = pd.DataFrame(
            [
                {
                    "Frame": thumb(r),
                    **{
                        k: r[k]
                        for k in (
                            "id",
                            "type",
                            "vehicle_class",
                            "track_id",
                            "status",
                            "colour",
                            "speed_kmh",
                            "plate",
                            "camera_id",
                            "ts",
                        )
                    },
                }
                for r in selected
            ]
        )
        table = st.dataframe(
            view.style.map(
                lambda v: "color:" + c.classes.get(v, ink), subset=["vehicle_class"]
            ),
            column_config={"Frame": st.column_config.ImageColumn()},
            row_height=60,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
        )
        idx = table.selection.rows
        row = selected[idx[0]] if idx and idx[0] < len(selected) else selected[0]
        left, right = st.columns([2, 1])
        file = c.evidence / row["clip_path"]
        if file.exists():
            left.video(str(file))
        else:
            left.warning("Clip unavailable")
        right.subheader(f"Review #{row['id']}")
        right.write(f"Source time {row['video_seconds']:.2f} s")
        if row["status"] == "pending_review" and can_review:
            for action in ["approved", "rejected"]:
                if right.button(
                    action[:-1].title() if action == "approved" else "Reject",
                    key=action + str(row["id"]),
                ):
                    db.review(row["id"], action)
                    st.rerun()
        else:
            right.info(row["status"].title())
        if watchlisted(row["plate"], c.plates):
            right.warning("Watchlist match · verify manually")
        if row["status"] == "approved" and can_review:
            right.download_button("Demo challan", challan(db, row["id"]), "demo.pdf")
        st.download_button("Filtered CSV", csv_text(selected), "events.csv")
        st.download_button("Filtered PDF", report(selected), "events.pdf")
    else:
        st.info("No events match these filters.")
with heat:
    if "analysis" in ss and ss.analysis.density.any():
        st.plotly_chart(
            px.imshow(
                ss.analysis.density,
                color_continuous_scale="Teal",
                template=template,
                title="Track observations by screen position",
            ),
            theme=None,
        )
    else:
        st.info("Run a camera to collect positions.")
    if "analysis" in ss and ss.analysis.samples.any():
        st.plotly_chart(
            px.imshow(
                ss.analysis.speeds(),
                title="Mean road speed · km/h",
                template=template,
                color_continuous_scale="Viridis",
            ),
            theme=None,
        )
    else:
        st.caption("Speed map needs calibration and measured motion.")
with reports:
    peak, spots = summary(db.counts(), rows)
    if peak:
        st.write(f"Peak processing hour · {peak[0][0]}:00 UTC · {peak[0][1]} crossings")
    if spots:
        st.write("Camera hotspots · pending and approved flags", dict(spots))
    if "analysis" in ss and "last" in ss:
        est = ss.analysis.forecast()
        if est is not None:
            st.write(
                f"Moving average · {est:.1f} crossings per {c.analytics.interval_s} s"
            )
        else:
            st.caption("Collect more complete periods for the moving average.")
        suggestion = ss.analysis.green(len(ss.last["stats"]["dwell"]), c.zone.capacity)
        st.caption(
            f"Classroom simulation only · occupancy-based green interval {suggestion} s. No signal controls connected."
        )

    st.caption("All camera sessions · UTC")
    if rows:
        st.download_button("Review report", report(rows), "report.pdf")
    if db.counts():
        st.download_button("Crossings CSV", csv_text(db.counts()), "counts.csv")
    if not rows and not db.counts():
        st.info("No records yet.")
with geometry:
    field = st.selectbox(
        "Geometry",
        [
            "line",
            "rules.stop",
            "zone.area",
            "rules.road",
            "rules.no_parking",
            "rules.crosswalk",
            "rules.roi",
        ],
    )
    st.caption(
        "Click two endpoints for a line, opposite corners for a signal region, or at least three vertices for a polygon."
    )
    if st.button("Capture frame"):
        ss.still = still()
    if ss.get("still") is not None:
        draw = components.declare_component(
            "draw", path=str(c.dashboard.drawing.resolve())
        )
        key = field + str(ss.get("drawing_revision", 0))
        points = draw(img=uri(ss.still), points=ss.get(key, []), key=key, default=[])
        if st.button("Clear points"):
            ss.drawing_revision = ss.get("drawing_revision", 0) + 1
            st.rerun()
        if st.button("Save geometry", disabled=not can_review):
            try:
                save_geometry(config, field, points)
                st.success("Saved for the next run")
            except ValueError as error:
                st.error(str(error))
db.db.close()
