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
st.sidebar.markdown(
    """<div class="tv-brand">
  <span class="tv-brand-mark">TV</span>
  <div>
    <div class="tv-brand-name">TrafficVision</div>
    <div class="tv-brand-sub">Control Desk</div>
  </div>
</div>""",
    unsafe_allow_html=True,
)
who = "reviewer"
if config.login_required:
    who = role(st.sidebar.text_input("Access token", type="password"))
    if who is None:
        st.info("Enter a viewer or reviewer token.")
        st.stop()
can_review = who == "reviewer"
st.sidebar.markdown('<div class="tv-sec">Appearance</div>', unsafe_allow_html=True)
dark = st.sidebar.toggle("Dark console", value=False)
t = THEMES["dark" if dark else "light"]
bg, surface, ink, border = t["bg"], t["surface"], t["ink"], t["border"]
def status_pill(status_text, palette):
    key = (status_text or "").lower()
    if key == "approved":
        fg, bg_c, label = palette["ok"], palette["ok_soft"], "Approved"
    elif key == "rejected":
        fg, bg_c, label = palette["danger"], palette["danger_soft"], "Rejected"
    else:
        fg, bg_c, label = palette["warn"], palette["warn_soft"], "Pending review"
    return (
        f'<span class="tv-pill" style="color:{fg};background:{bg_c};'
        f'border-color:{fg}33">{label}</span>'
    )


st.markdown(
    f"""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

:root {{
  --tv-bg: {bg};
  --tv-surface: {surface};
  --tv-surface-alt: {t["surface_alt"]};
  --tv-ink: {ink};
  --tv-muted: {t["muted"]};
  --tv-border: {border};
  --tv-border-strong: {t["border_strong"]};
  --tv-accent: {t["accent"]};
  --tv-accent-hover: {t["accent_hover"]};
  --tv-accent-soft: {t["accent_soft"]};
  --tv-accent-ink: {t["accent_ink"]};
}}

html, body, [class*="css"], .stApp {{
  font-family: {FONT_SANS};
  background: var(--tv-bg);
  color: var(--tv-ink);
}}

header[data-testid=stHeader] {{
  background: var(--tv-bg);
  border-bottom: 1px solid var(--tv-border);
  height: 2.75rem;
}}

[data-testid=stAppDeployButton], #MainMenu {{
  display: none;
}}

div.stMainBlockContainer {{
  max-width: 1420px;
  padding: 2rem 2.25rem 3.5rem;
}}

[data-testid=stSidebar] {{
  background: var(--tv-surface);
  border-right: 1px solid var(--tv-border);
}}

[data-testid=stSidebarUserContent] {{
  padding: 1.4rem 1.15rem 2rem;
}}

[data-testid=stSidebar] label p,
[data-testid=stSidebar] p {{
  color: var(--tv-ink);
  font-size: 0.875rem;
}}

.tv-brand {{
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 2px 0 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--tv-border);
}}
.tv-brand-mark {{
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: var(--tv-accent);
  color: var(--tv-accent-ink);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: {FONT_MONO};
  font-size: 13px;
  font-weight: 600;
  letter-spacing: -0.04em;
  flex-shrink: 0;
}}
.tv-brand-name {{
  font-size: 0.98rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--tv-ink);
  line-height: 1.15;
}}
.tv-brand-sub {{
  font-family: {FONT_MONO};
  font-size: 0.66rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--tv-muted);
}}

.tv-sec {{
  font-family: {FONT_MONO};
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--tv-muted);
  margin: 14px 0 4px;
}}

.tv-masthead {{
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--tv-border);
}}
.tv-eyebrow {{
  font-family: {FONT_MONO};
  font-size: 0.72rem;
  font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--tv-muted);
  margin-bottom: 4px;
}}
.tv-title {{
  font-size: 1.85rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.12;
  color: var(--tv-ink);
  margin: 0;
}}
.tv-meta {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}}

.tv-pill {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--tv-border);
  background: var(--tv-surface-alt);
  font-family: {FONT_MONO};
  font-size: 0.71rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  white-space: nowrap;
}}
.tv-dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}}

div[data-testid=stMetric] {{
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 10px;
  padding: 14px 16px 13px;
  box-shadow: 0 1px 2px rgba(28, 33, 38, 0.04);
}}
div[data-testid=stMetricLabel] p {{
  font-family: {FONT_MONO};
  font-size: 0.7rem !important;
  font-weight: 500;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--tv-muted) !important;
}}
div[data-testid=stMetricValue] {{
  font-family: {FONT_MONO};
  font-size: 1.6rem !important;
  font-weight: 600;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
  color: var(--tv-ink) !important;
}}

div[data-testid=stVerticalBlockBorderWrapper] {{
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 10px;
}}

.tv-telemetry {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 8px;
  padding: 9px 12px;
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 8px;
  font-family: {FONT_MONO};
  font-size: 0.76rem;
  color: var(--tv-muted);
}}
.tv-telemetry strong {{
  color: var(--tv-ink);
  font-weight: 600;
}}

.tv-panel {{
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 10px;
  padding: 14px 16px;
  margin-bottom: 12px;
}}
.tv-panel-title {{
  font-family: {FONT_MONO};
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--tv-muted);
  margin: 0 0 10px;
}}

.tv-ledger {{
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 10px;
  overflow: hidden;
  margin-bottom: 10px;
}}
.tv-ledger-head, .tv-ledger-row {{
  display: grid;
  grid-template-columns: 1fr 48px 48px;
  align-items: center;
  padding: 9px 13px;
  gap: 8px;
}}
.tv-ledger-head {{
  background: var(--tv-surface-alt);
  border-bottom: 1px solid var(--tv-border);
  font-family: {FONT_MONO};
  font-size: 0.67rem;
  font-weight: 600;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--tv-muted);
}}
.tv-ledger-row {{
  border-bottom: 1px solid var(--tv-border);
  font-size: 0.87rem;
}}
.tv-ledger-row:last-child {{
  border-bottom: none;
}}
.tv-ledger-label {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--tv-ink);
  font-weight: 500;
}}
.tv-num {{
  text-align: right;
  font-family: {FONT_MONO};
  font-size: 0.83rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--tv-ink);
}}

.tv-kpi-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}}
.tv-kpi {{
  background: var(--tv-surface);
  border: 1px solid var(--tv-border);
  border-radius: 10px;
  padding: 14px 16px;
}}
.tv-kpi-label {{
  font-family: {FONT_MONO};
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--tv-muted);
  margin-bottom: 6px;
}}
.tv-kpi-value {{
  font-family: {FONT_MONO};
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--tv-ink);
  letter-spacing: -0.02em;
}}
.tv-kpi-sub {{
  font-size: 0.78rem;
  color: var(--tv-muted);
  margin-top: 3px;
}}

.tv-kv {{
  display: grid;
  grid-template-columns: 112px 1fr;
  gap: 6px 10px;
  font-size: 0.84rem;
  margin: 8px 0 12px;
}}
.tv-kv dt {{
  font-family: {FONT_MONO};
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--tv-muted);
}}
.tv-kv dd {{
  margin: 0;
  color: var(--tv-ink);
  font-weight: 500;
  font-family: {FONT_MONO};
  font-size: 0.82rem;
}}

[data-testid=stImage] img, video {{
  border-radius: 10px;
  border: 1px solid var(--tv-border);
}}

[role=tablist] {{
  gap: 20px;
  border-bottom: 1px solid var(--tv-border);
  margin-top: 8px;
  margin-bottom: 16px;
}}
[role=tab] {{
  background: transparent !important;
  border: none !important;
  padding: 10px 2px !important;
  border-bottom: 2px solid transparent !important;
  border-radius: 0 !important;
}}
[role=tab] p {{
  font-size: 0.9rem !important;
  font-weight: 500 !important;
  color: var(--tv-muted) !important;
}}
[role=tab][aria-selected="true"] {{
  border-bottom: 2px solid var(--tv-accent) !important;
}}
[role=tab][aria-selected="true"] p {{
  color: var(--tv-ink) !important;
  font-weight: 600 !important;
}}

h1, h2, h3, h4 {{
  color: var(--tv-ink) !important;
  letter-spacing: -0.025em;
}}

label p, [data-testid=stCaptionContainer] p {{
  color: var(--tv-muted);
}}

.stButton button, .stDownloadButton button {{
  border-radius: 8px;
  font-weight: 500;
  border: 1px solid var(--tv-border-strong);
  transition: border-color 0.12s ease, background 0.12s ease;
}}
.stButton button:hover, .stDownloadButton button:hover {{
  border-color: var(--tv-accent);
  color: var(--tv-accent);
}}
.stButton button[kind=primary] {{
  background: var(--tv-accent);
  border-color: var(--tv-accent);
  color: var(--tv-accent-ink);
  font-weight: 600;
}}
.stButton button[kind=primary]:hover {{
  background: var(--tv-accent-hover);
  border-color: var(--tv-accent-hover);
  color: var(--tv-accent-ink);
}}
.stButton button:focus-visible, .stDownloadButton button:focus-visible {{
  outline: 2px solid var(--tv-accent);
  outline-offset: 2px;
}}

@media (max-width: 900px) {{
  div.stMainBlockContainer {{
    padding: 1.25rem 1rem 2.5rem;
  }}
  .tv-title {{
    font-size: 1.45rem;
  }}
}}
</style>""",
    unsafe_allow_html=True,
)
st.sidebar.markdown('<div class="tv-sec">Source</div>', unsafe_allow_html=True)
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
st.sidebar.markdown('<div class="tv-sec">Optics &amp; Privacy</div>', unsafe_allow_html=True)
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
st.sidebar.markdown('<div class="tv-sec">Signal Logic</div>', unsafe_allow_html=True)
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
st.sidebar.markdown('<div class="tv-sec">Session</div>', unsafe_allow_html=True)
start = st.sidebar.button(
    "Start monitoring", disabled=not can_review, type="primary", width="stretch"
)
st.sidebar.button("Stop", width="stretch")
st.sidebar.caption("Educational demo · Human review required")
if not c.zone.calibration:
    st.sidebar.info(
        "Add measured road dimensions in config.yaml to enable speed and queue estimates."
    )
role_label = "Reviewer" if can_review else "Viewer"
st.markdown(
    f"""<div class="tv-masthead">
  <div>
    <div class="tv-eyebrow">Camera · {c.camera_id.upper()}</div>
    <h1 class="tv-title">Traffic monitor</h1>
  </div>
  <div class="tv-meta">
    <span class="tv-pill">{source_type}</span>
    <span class="tv-pill">{c.image.privacy} blur</span>
    <span class="tv-pill">{role_label}</span>
  </div>
</div>""",
    unsafe_allow_html=True,
)
metrics = [col.empty() for col in st.columns(5)]
main, side = st.columns([3, 1])
video = main.empty()
caption = main.empty()
with side:
    st.markdown('<div class="tv-panel-title">Crossings</div>', unsafe_allow_html=True)
    tally = st.empty()
    detail = st.empty()
    status = st.empty()


def ledger_html(counts_map=None):
    rows_html = "".join(
        f'<div class="tv-ledger-row">'
        f'<span class="tv-ledger-label">'
        f'<span class="tv-dot" style="background:{class_color(label)}"></span>'
        f"{label.title()}</span>"
        f'<span class="tv-num">{counts_map[label, "in"] if counts_map is not None else "—"}</span>'
        f'<span class="tv-num">{counts_map[label, "out"] if counts_map is not None else "—"}</span>'
        f"</div>"
        for label in c.classes
    )
    return (
        '<div class="tv-ledger">'
        '<div class="tv-ledger-head"><span>Class</span>'
        '<span style="text-align:right">In</span>'
        '<span style="text-align:right">Out</span></div>'
        f"{rows_html}</div>"
    )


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
    caption.markdown(
        f'<div class="tv-telemetry">'
        f'<span>Time <strong>{f["time"]:.1f} s</strong> &nbsp;·&nbsp; '
        f'Throughput <strong>{f["fps"]:.1f} FPS</strong></span>'
        f"{signal_badge(f['signal'], t)}"
        f"</div>",
        unsafe_allow_html=True,
    )
    tally.markdown(ledger_html(f["counts"]), unsafe_allow_html=True)
    dwell = max(a["dwell"].values(), default=0)
    queue_txt = a["queue"] if a["queue"] is not None else "—"
    detail.markdown(
        f'<div class="tv-telemetry" style="margin-top:0;margin-bottom:10px">'
        f"<span>Queue <strong>{queue_txt}</strong></span>"
        f"<span>Max dwell <strong>{dwell:.1f} s</strong></span>"
        f"</div>",
        unsafe_allow_html=True,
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
        caption.markdown(
            f'<div class="tv-telemetry">'
            f"<span>Sample preview &nbsp;·&nbsp; Click <strong>Start monitoring</strong> to run detection</span>"
            f"{signal_badge('UNKNOWN', t)}"
            f"</div>",
            unsafe_allow_html=True,
        )
    elif ss.get("still") is not None:
        video.image(ss.still, channels="BGR", width="stretch")
    else:
        video.info(
            "Start monitoring to load a frame. The sample downloads on first use."
        )
    tally.markdown(ledger_html(), unsafe_allow_html=True)
    detail.markdown(
        '<div class="tv-telemetry" style="margin-top:0;margin-bottom:10px">'
        "<span>Queue <strong>—</strong></span>"
        "<span>Max dwell <strong>—</strong></span>"
        "</div>",
        unsafe_allow_html=True,
    )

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
chart_palette = {label: class_color(label) for label in c.classes}
template = go.layout.Template(
    layout=dict(
        paper_bgcolor=surface,
        plot_bgcolor=surface,
        font=dict(color=ink, family=FONT_SANS, size=12),
        colorway=list(chart_palette.values()),
        margin=dict(l=48, r=24, t=54, b=44),
        title=dict(font=dict(size=15, color=ink), x=0.01),
        xaxis=dict(
            gridcolor=t["grid"],
            linecolor=border,
            zeroline=False,
            tickfont=dict(family=FONT_MONO, size=11, color=t["muted"]),
        ),
        yaxis=dict(
            gridcolor=t["grid"],
            linecolor=border,
            zeroline=False,
            tickfont=dict(family=FONT_MONO, size=11, color=t["muted"]),
        ),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=t["muted"]),
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
    )
)
DENSITY_SCALE = [[0.0, t["surface_alt"]], [0.45, "#E8A880"], [1.0, t["accent"]]]
SPEED_SCALE = [[0.0, "#3A506B"], [0.5, "#D9A441"], [1.0, "#B42318"]]
with charts:
    counts = db.counts()
    if counts:
        data = (
            pd.DataFrame(counts)
            .groupby("class", as_index=False)[["in_count", "out_count"]]
            .sum()
            .melt(id_vars="class")
        )
        data["variable"] = data["variable"].map({"in_count": "In", "out_count": "Out"})
        fig = px.bar(
            data,
            x="variable",
            y="value",
            color="class",
            barmode="group",
            color_discrete_map=chart_palette,
            template=template,
            title="Recorded crossings · all sessions",
            labels={"variable": "Direction", "value": "Crossings", "class": "Class"},
        )
        fig.update_traces(marker_line_width=0)
        st.plotly_chart(fig, theme=None, width="stretch")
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
                lambda v: "color:" + class_color(v, ink), subset=["vehicle_class"]
            ),
            column_config={"Frame": st.column_config.ImageColumn()},
            row_height=60,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            width="stretch",
        )
        idx = table.selection.rows
        row = selected[idx[0]] if idx and idx[0] < len(selected) else selected[0]
        left, right = st.columns([1.9, 1.1])
        file = c.evidence / row["clip_path"]
        if file.exists():
            left.video(str(file))
        else:
            left.warning("Clip unavailable")
        with right:
            speed_txt = "—" if row["speed_kmh"] is None else f"{row['speed_kmh']:.1f} km/h"
            plate_txt = row["plate"] or "—"
            colour_txt = row["colour"] or "—"
            st.markdown(
                f'<div class="tv-panel">'
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">'
                f'<span class="tv-panel-title" style="margin:0">Event #{row["id"]}</span>'
                f"{status_pill(row['status'], t)}"
                f"</div>"
                f'<dl class="tv-kv">'
                f"<dt>Rule</dt><dd>{row['type'].replace('_', ' ')}</dd>"
                f"<dt>Class</dt><dd>{row['vehicle_class'].title()} · #{row['track_id']}</dd>"
                f"<dt>Camera</dt><dd>{row['camera_id']}</dd>"
                f"<dt>Time</dt><dd>{row['video_seconds']:.2f} s</dd>"
                f"<dt>Speed</dt><dd>{speed_txt}</dd>"
                f"<dt>Colour</dt><dd>{colour_txt}</dd>"
                f"<dt>Plate</dt><dd>{plate_txt}</dd>"
                f"</dl></div>",
                unsafe_allow_html=True,
            )
            if row["status"] == "pending_review" and can_review:
                b1, b2 = st.columns(2)
                if b1.button(
                    "Approve",
                    key="approved" + str(row["id"]),
                    type="primary",
                    width="stretch",
                ):
                    db.review(row["id"], "approved")
                    st.rerun()
                if b2.button(
                    "Reject",
                    key="rejected" + str(row["id"]),
                    width="stretch",
                ):
                    db.review(row["id"], "rejected")
                    st.rerun()
            if watchlisted(row["plate"], c.plates):
                st.warning("Watchlist match · verify manually")
            if row["status"] == "approved" and can_review:
                st.download_button(
                    "Download demo challan PDF",
                    challan(db, row["id"]),
                    "demo.pdf",
                    width="stretch",
                )
        d1, d2, _ = st.columns([1, 1, 3])
        d1.download_button(
            "Filtered CSV", csv_text(selected), "events.csv", width="stretch"
        )
        d2.download_button(
            "Filtered PDF", report(selected), "events.pdf", width="stretch"
        )
    else:
        st.info("No events match these filters.")
with heat:
    if "analysis" in ss and ss.analysis.density.any():
        st.plotly_chart(
            px.imshow(
                ss.analysis.density,
                color_continuous_scale=DENSITY_SCALE,
                template=template,
                title="Track observations by screen position",
            ),
            theme=None,
            width="stretch",
        )
    else:
        st.info("Run a camera to collect positions.")
    if "analysis" in ss and ss.analysis.samples.any():
        st.plotly_chart(
            px.imshow(
                ss.analysis.speeds(),
                title="Mean road speed · km/h",
                template=template,
                color_continuous_scale=SPEED_SCALE,
            ),
            theme=None,
            width="stretch",
        )
    else:
        st.caption("Speed map needs calibration and measured motion.")
with reports:
    peak, spots = summary(db.counts(), rows)
    cards = []
    if peak:
        cards.append(
            ("Peak hour (UTC)", f"{peak[0][0]}:00", f"{peak[0][1]} crossings recorded")
        )
    else:
        cards.append(("Peak hour (UTC)", "—", "No crossing records yet"))
    spot_map = dict(spots)
    total_spots = sum(spot_map.values())
    spot_sub = (
        ", ".join(f"{k}: {v}" for k, v in spot_map.items())
        if spot_map
        else "No pending or approved flags"
    )
    cards.append(("Active hotspots", str(total_spots), spot_sub))
    if "analysis" in ss and "last" in ss:
        est = ss.analysis.forecast()
        cards.append(
            (
                "Moving average",
                f"{est:.1f}" if est is not None else "—",
                f"Crossings per {c.analytics.interval_s} s interval",
            )
        )
        suggestion = ss.analysis.green(len(ss.last["stats"]["dwell"]), c.zone.capacity)
        cards.append(
            (
                "Simulated green",
                f"{suggestion} s",
                "Heuristic only · no signal connected",
            )
        )
    cards_html = "".join(
        f'<div class="tv-kpi">'
        f'<div class="tv-kpi-label">{label}</div>'
        f'<div class="tv-kpi-value">{value}</div>'
        f'<div class="tv-kpi-sub">{sub}</div>'
        f"</div>"
        for label, value, sub in cards
    )
    st.markdown(f'<div class="tv-kpi-grid">{cards_html}</div>', unsafe_allow_html=True)
    st.caption("All camera sessions · UTC timestamps")
    e1, e2, _ = st.columns([1, 1, 3])
    if rows:
        e1.download_button(
            "Review report PDF", report(rows), "report.pdf", width="stretch"
        )
    if db.counts():
        e2.download_button(
            "Crossings CSV", csv_text(db.counts()), "counts.csv", width="stretch"
        )
    if not rows and not db.counts():
        st.info("No records yet.")
with geometry:
    g1, g2 = st.columns([3, 1])
    field = g1.selectbox(
        "Geometry target",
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
    g2.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    if g2.button("Capture frame", width="stretch"):
        ss.still = still()
    st.caption(
        "Click two endpoints for a line, opposite corners for a signal region, or at least three vertices for a polygon."
    )
    if ss.get("still") is not None:
        draw = components.declare_component(
            "draw", path=str(c.dashboard.drawing.resolve())
        )
        key = field + str(ss.get("drawing_revision", 0))
        points = draw(img=uri(ss.still), points=ss.get(key, []), key=key, default=[])
        z1, z2, _ = st.columns([1, 1, 3])
        if z1.button("Clear points", width="stretch"):
            ss.drawing_revision = ss.get("drawing_revision", 0) + 1
            st.rerun()
        if z2.button(
            "Save geometry",
            disabled=not can_review,
            type="primary",
            width="stretch",
        ):
            try:
                save_geometry(config, field, points)
                st.success("Saved for the next run")
            except ValueError as error:
                st.error(str(error))
db.db.close()
