# Traffic AI

An educational traffic monitor for a fixed camera. Each flag is a prompt for a person to review the scene. It has no legal authority.

![Blurred Intel sample with demo overlay](docs/demo.gif)

## Run in Antigravity

Extract the ZIP and open the folder containing app.py. Open the terminal in that folder. Use Python 3.12, the version tested here. A virtual environment keeps packages local to this project.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python.exe -m scripts.integration
.venv\Scripts\python.exe -m streamlit run app.py
```

**Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m scripts.integration
python -m streamlit run app.py
```

For macOS skip the CPU index step. For NVIDIA use the compatible PyTorch and torchvision pair from https://pytorch.org/get-started/locally/ instead of CPU wheels. Other platforms and Python versions are UNVERIFIED. Check with python -m pip check. Install FFmpeg on PATH for H.264 browser playback. Without it, view mp4v files locally.

The integration command downloads the model and sample, checks for crossings and writes outputs/traffic.mp4. Wait for the output before starting Streamlit. Open the local address printed in the terminal. Select Sample then Start monitoring. Stop before adjusting settings or reviewing flags. A second run adds another session to the database.

## Follow the data

```mermaid
flowchart LR
    A[Video or camera] --> B[YOLO boxes]
    B --> C[ByteTrack IDs]
    C --> D[Counts and zone occupancy]
    D --> E[Motion and rules]
    E --> F[Evidence and SQLite]
    F --> G[Streamlit review]
```

YOLO draws a box around each object. ByteTrack connects boxes over time. The bottom centre approximates contact with the road. A small band around a line prevents noisy counts. With a line drawn left to right, moving down counts as in. Reverse the endpoints to reverse that convention.

Use Draw zones to click points on the camera frame. Set each area to match the actual road before interpreting results. Coordinates in config.yaml are fractions of frame width and height. Example polygons illustrate the rules in a parking lot. For calibrated speed, replace zone.calibration with measured geometry. Supply four corners of one road rectangle in order, starting at the top left, then top right, bottom right, bottom left. Set width_m and length_m to its measured sides. This projection, called a homography, only applies to points on the same flat road surface. Outside it the speed is unavailable.

Set rules.schedule to a repeating list of [state, duration in seconds] pairs beginning at source time zero. Otherwise the manual state takes priority over colour sampling in rules.roi. UNKNOWN disables red flags when there is no region. Speed-based rules and queue length need calibration. Dwell means time spent inside the zone. Congestion uses capacity thresholds and increases a level for slow mean speed.

## Repeatable checks

Run these in the activated environment. The unit tests avoid network and GPU. The integration and demo commands use actual weights.

```bash
python -m ruff check .
python -m mypy src scripts
python -m pytest -q
python -m scripts.integration
python -m scripts.demo
python -m scripts.run --source data/road.mp4 --seconds 10
python -m scripts.run --source 0
```

## Data and licensing

Intel IoT DevKit [sample videos](https://github.com/intel-iot-devkit/sample-videos) under [CC BY 4.0](https://github.com/intel-iot-devkit/sample-videos/blob/master/LICENSE). The preview trims, resizes, annotates and obscures the original. The source videos are downloaded separately.

| File | Bytes | Phase |
|---|---:|---|
| [car-detection.mp4](https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/car-detection.mp4) | 2811553 | 1, failed continuous tracking in 2 |
| [person-bicycle-car-detection.mp4](https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4) | 6031199 | 2 onward |

[YOLOv8n weights](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt) come from Ultralytics. Check its AGPL-3.0 and commercial terms before redistributing or deploying. Only load trusted weights. No custom training dataset is included.

## Limitations

Occlusion and overhead camera angles can split one track or lose a crossing. Night, rain, shadows, plate blur and poor calibration degrade results. Colours are rough HSV estimates of hue, saturation and brightness. File timing assumes a constant frame rate. Webcam timing includes processing delays. Evidence uses up to half the clip before and half after the event, truncated at recording boundaries. Review privately before sharing. Use only footage you have permission to process.

## What I measured

These are smoke tests on the downloaded Intel clip. The verification machine used Python 3.12.14 and CPU inference. Run `python -m scripts.evaluate` from the project root to repeat. This creates local validation images in outputs/validation. Only run it with the matching clip, model and hand labels.

| Check | Observed result |
|---|---|
| First 10 seconds, integration | One pedestrian crossing out |
| First 20 seconds, manually reviewed | One pedestrian and one car crossing out |
| First 20 seconds, automatic | One pedestrian and one car crossing out |
| Sum of absolute per-class direction errors | 0 on those two crossings |
| YOLOv8n mAP50–95 | 0.9567 |
| YOLOv8n mAP50 | 1.0000 |
| Real-world speed error | UNVERIFIED, no measured reference |
| Helmet or plate accuracy | UNVERIFIED, no labelled split or specialized weights |

The evaluation uses only eight hand-boxed Intel video frames, four each for one person and one car, selected from the same scene used for development. Frames use zero-based indices and pixel bounds in evaluation.annotations. The labels were estimated by visual inspection. The script generates a local Ultralytics dataset specification and runs validation only. No model training occurs. Mean average precision measures the quality of matched detections at different overlap thresholds. This tiny, correlated example cannot establish accuracy for other classes, cameras or violations. See the failed overhead tracking case in docs/PROGRESS.md.

For a measured speed check, provide zone.calibration and an evaluation.speed_reference object containing track_id, start in source seconds, duration in seconds and metres actually travelled in that interval. Supply your own annotations and counts for a different video. The script compares mean estimated speed over the interval against measured distance divided by time. The unit test with a synthetic road checks the calculation only.

## Camera and review guide

- File paths refer to the machine running Streamlit. Use local video files, an integer webcam device, or a trusted RTSP stream configured through .env. RTSP is a live camera video protocol. Keep the RTSP address out of shell history. Use the dashboard for this source.
- Stop the active session before editing settings. The last frame stays visible. The displayed FPS is average processing throughput, including rendering delays. Zone occupancy, queue size in vehicles and dwell time use current tracks. Counts are cumulative crossings for the active run. Stored reports aggregate repeated sessions, so replaying a clip adds another set of records.
- In Violations, choose a filter and select a row for playback. Verify the rule, location and timestamp before approval. Approval or rejection is final through this UI. A demo challan is available only for approved events. A logged UTC time is processing time. The separate video_seconds field is the position in the source video.
- **Private data** includes outputs, the database and CSV, source videos and evidence. Blur mode objects obscures tracked boxes and can miss objects. Full blurs the whole frame before drawing. Private does no blurring. Plate text can still be stored if OCR is enabled. Avoid sharing the database. Inspect every public frame. Evidence media and related rows expire when the database opens or the alert worker checks retention. Full annotated videos, exported files and validation frames require separate cleanup.
- Chart counts and peak hours describe when the program processed crossings. The forecast averages completed periods, including empty periods. The signal suggestion scales with last occupancy. It cannot operate a traffic signal. The speed grid uses available calibrated vehicle observations only.
- Only run on a trusted local machine. The dashboard starts in single-user reviewer mode on loopback. For a shared demo enable login_required, set separate strong VIEWER_TOKEN and REVIEWER_TOKEN values in .env and use HTTPS through a trusted deployment. Tokens act as passwords. This demo lacks individual accounts, audit trails and production access controls. The viewer can see saved images. Use blurred evidence.

## Optional services

Copy .env.example to .env and fill in only entries for features you use. The sample and single-camera mode require no credentials. The Streamlit dashboard and FastAPI service use the same SQLite file. The API always requires a token. Use the Authorize control in the local interactive docs at http://127.0.0.1:8100/docs after starting it.

```bash
python -m scripts.check_api
python -m scripts.check_multi
python -m uvicorn api.main:app --host 127.0.0.1 --port 8100
```

A viewer can read GET /counts, /cameras and /violations. A reviewer can also use POST /violations/{key}/review?status=approved or rejected. The local access check expects 401, 200 and 403 for missing authentication, permitted reading and denied review.

For concurrent streams, configure a cameras mapping. Give each camera a unique key containing letters, digits, hyphens or underscores. Set name, source_env_key, lat, lon and profile for each entry. Put a video path, webcam index or RTSP URL in the matching .env variable. Use real latitude and longitude and set profile to null to inherit the main configuration or to a separate complete YAML file calibrated for that camera. Run `python -m scripts.multi` in another terminal, then open Camera network in the dashboard. Folium loads online map tiles. Its markers show recent counts when the workers update. The two-input smoke test uses temporary test coordinates and replays the sample twice. Actual RTSP and webcam performance are UNVERIFIED.

To enable alerts set the chosen channel flag in config.yaml, provide its .env credentials and run one instance of `python -m scripts.alerts`. The worker sends event summaries and a daily UTC summary. Email uses encrypted SMTP. Telegram requires the bot token and chat ID. Failed operations remain in the local outbox for retry. Leaving both channels disabled prevents delivery. Only the simulated delivery failure and retry were tested.

See [custom detector training](docs/TRAINING.md) for the plate and rider modules. They remain off until compatible trusted weights are supplied. The default COCO object detector does not locate plates or distinguish helmets. OCR reads text only on flagged vehicle crops. The two optional OpenCV packages use the same version since EasyOCR depends on the headless wheel and Ultralytics depends on the regular wheel. Keep the OCR experiment in its own environment if native library conflicts occur.

```bash
python -m pip install -r requirements-ocr.txt
python -m pip install -r requirements-export.txt
python -m scripts.export onnx
python -m scripts.export openvino
```

ONNX and OpenVINO are alternative deployment formats. Both exports were created locally and opened for format checks. The dashboard continues using PyTorch. There is no measured acceleration claim.

## Docker and continuous integration

```bash
docker build -t traffic-ai:local .
docker run --rm -p 127.0.0.1:8501:8501 -v traffic-models:/app/models -v traffic-data:/app/data -v traffic-outputs:/app/outputs -v traffic-evidence:/app/evidence traffic-ai:local
```

Open http://127.0.0.1:8501 and start Sample. Volumes preserve downloads, outputs and evidence. The image excludes secrets, videos and model weights. A local config edit inside the container will be lost on removal unless you persist config.yaml. The workflow in .github/workflows checks style, types, synthetic tests and API permissions. Remote CI execution is UNVERIFIED.

## Where to look in the code

| File | Responsibility |
|---|---|
| config.yaml and src/config.py | All scene settings and validation |
| src/video.py, detector.py, counter.py | Frame loop, model, tracking and directed counts |
| src/zones.py, speed.py, violations/ | Occupancy, projected motion and review rules |
| src/evidence.py, database.py | Rolling video buffer, storage, review and expiry |
| src/ocr.py, riders.py, enhance.py | Optional specialist models, image filters and privacy |
| src/analytics.py, reports.py, alerts.py | Statistics, PDF output and queued messages |
| app.py, drawing/, src/cameras.py | Dashboard, coordinate editor and live map |
| api/main.py, src/access.py | HTTP interface and roles |
| scripts/, tests/, docs/ | Commands, offline tests and project notes |

Runtime packages are pinned to locally observed versions. NumPy and OpenCV handle frames and geometry. PyTorch, torchvision and Ultralytics run detection. Supervision supplies ByteTrack. PyYAML, Pydantic and python-dotenv validate settings and read credentials. Streamlit, pandas, Plotly and Folium render the UI. ReportLab builds PDFs. FastAPI and Uvicorn serve HTTP requests. Development packages cover linting, type checks, testing and HTTP test requests. The Python standard library provides SQLite, CSV, scheduling, SMTP and Telegram HTTPS requests.

## Troubleshooting

- If downloading fails, use the matching URL and destination printed by the program. Check the SHA-256 digest against config.yaml before placing downloaded weights or clips there. The preset points at models/yolov8n.pt and data/road.mp4.
- If a different camera produces meaningless flags, redraw the line, stop line and polygons. The sample boundaries have no authority outside the demo. A blank speed card means no valid projection or too little track history.
- For a clean project, keep generated videos, evidence, the local database, credentials and weights outside the source archive. After code changes, restart Streamlit. Automatic file watching is disabled to avoid scanning the virtual environment.
- The system was verified locally on Linux. Windows, real cameras, delivery credentials and remote CI are UNVERIFIED. Docker built locally after using the cloud environment's CA bundle as a temporary build secret. Container startup has not been verified.
