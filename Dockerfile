FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# One installation layer avoids duplicating PyTorch on VFS-based engines.
RUN --mount=type=bind,source=.,target=/source \
    --mount=type=secret,id=proxy_ca \
    set -e; \
    if [ -f /run/secrets/proxy_ca ]; then export PIP_CERT=/run/secrets/proxy_ca; fi; \
    apt-get update; \
    apt-get install -y --no-install-recommends libgl1 libglib2.0-0 ffmpeg; \
    rm -rf /var/lib/apt/lists/*; \
    useradd --create-home monitor; \
    cp -R /source/. /app/; \
    chown -R monitor:monitor /app; \
    python -m pip install --no-compile torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu; \
    python -m pip install --no-compile -r requirements.txt; \
    YOLO_CONFIG_DIR=/tmp/yolo python -B -c "import cv2, streamlit, supervision, ultralytics; from src.config import load; print(load().camera_id)"
USER monitor
EXPOSE 8501
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.headless=true"]
