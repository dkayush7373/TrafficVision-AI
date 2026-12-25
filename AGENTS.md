# traffic-ai project instructions

Read this and docs/PROGRESS.md before each session. The user wants a complete source handoff for Antigravity, sequential phases without confirmation, **no commits, pushes, Git configuration or tags**. The initial environment question has already been asked. Use the available terminal. This is an educational portfolio demo only.

## Workflow
Act as a senior computer vision mentor to a beginner ISE student. Explain each step briefly, defining unfamiliar terms. Give a plan (up to six bullets), files with purpose and complete source, exact commands and actual outputs, two lessons and two limits. Ask at most one question only when truly blocked. State assumptions and proceed. Never invent versions, paths, URLs, datasets, APIs, scores, FPS or results. Mark anything unverified UNVERIFIED with a way to check. Check pip show and real signatures or official documentation before relying on libraries. Run and show results or give commands and wait for results if no terminal. Explain dependencies. Keep changes small. Put thresholds, coordinates, class IDs and paths in validated config.yaml. Name missing keys on startup. End each phase with an artifact and docs/PROGRESS.md covering work, decisions, bugs and next step. Run python -m ruff check ., python -m mypy src scripts and python -m pytest -q. Keep unit tests synthetic, offline, subsecond and CPU-only. Check a ten-second real clip with nonzero counts and output. Do phases in order.

## Roadmap
1. Python 3.10–3.12 venv, validated config, OpenCV video/file/webcam/RTSP, Ultralytics YOLOv8n and FPS overlay. Optional v8s. Six classes car, bus, truck, motorcycle, bicycle, person.
2. Supervision ByteTrack, unique IDs, in/out per class. Bottom centre signed finite line crossings with hysteresis, once per ID. Use supervision zones where appropriate or built-in model.track fallback.
3. Polygon zones, capacity and mean speed congestion, queue, dwell, pedestrians and coarse HSV colour.
4. Speed via cv2.getPerspectiveTransform with four points and known metres, bottom-centre distance over at least half a second and median smoothing. Red signal from schedule, manual or smoothed HSV ROI in order, direction and grace time, once per cycle per track. Wrong way via averaged N-frame motion, minimum age and displacement, cosine vs lane. Parking via low speed and dwell in restricted polygon. Detect stop-line and zebra blocking. Jaywalking requires persistent road occupancy outside crosswalk. Deduplicate track/type with cooldown. Ring buffer for pre/post five-second clips plus snapshot, pending_review, SQLite and CSV. Parameterise SQL and store relative evidence paths.
5. Polished Streamlit dashboard, dark #0B0F19 and #121826, cyan accent and status colours, light mode, rounded cards, one font, consistent classes. Settings sidebar, five metrics, live video, Charts, Violations, Heatmap, Reports tabs, pandas and custom Plotly, CSS, loading/empty/error states. Filtered thumbnail table, select to replay, approve/reject, CSV/PDF, interactive config drawing.
6. README GIF and architecture, demo script and LinkedIn draft.
7. Separate licensed plate detector (COCO lacks plates), crop only on violation, upscale and threshold for EasyOCR, Indian regex, retry once, low confidence or empty UNREADABLE. Watchlist and reviewer-approved PDFs only with DEMO - NOT A LEGAL NOTICE.
8. Helmet/no_helmet trained model, rider box containment, triple riding, Colab training guide and real mAP when available. Front seatbelt/phone optional.
9. Night/rain/fog enhancement, stabilisation and face/plate blur.
10. Telegram/email alerts with retry queue and scheduled reports.
11. Density and speed heatmaps, moving average forecast, signal timing suggestion, peak hours and hotspots.
12. Multiple cameras, Folium map, FastAPI and login roles.
13. ONNX/OpenVINO export, evaluate mAP and count/speed errors against annotations. Optional Next.js.
14. Docker, GitHub Actions, final README and demo video.

Do not add accidents, near misses, emergency vehicles, tailgating, U-turns, lane changes, anomalies or natural language search without request. Custom training tasks are research grade. Never claim legal reliability. Explain limits and closest honest alternatives.

## Storage and failure rules
Use violations(id,ts,camera_id,type,track_id,vehicle_class,colour,plate,plate_conf,speed_kmh,image_path,clip_path,status), counts(ts,camera_id,class,in_count,out_count), cameras(id,name,source_env_key,lat,lon). Keep secrets in ignored .env with .env.example. Ignore models, data, evidence, large media. Cite dataset URL, size, license and phase, check each license. Blur all public demos. Auto-delete expired evidence. README must mention night, occlusion, plate blur and camera angle. Missing/corrupt input raises RuntimeError naming file. Log CPU fallback once. Give manual weights URL on download failure. Use FFmpeg H.264 if available, else keep mp4v. Keep source under src, scripts, app.py, api, tests and docs with requirements, pyproject, config and README at root.
