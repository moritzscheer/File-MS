FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ffmpeg \
        libavcodec-dev \
        libavformat-dev \
        libavutil-dev \
        tesseract-ocr \
        tesseract-ocr-deu \
        tesseract-ocr-eng \
        libenchant-2-2 \
        && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./
COPY backend/ ./
COPY common/ ./common/

RUN pip install --no-cache-dir -r requirements.txt

ENV PYTHONPATH=/app

EXPOSE 5321

CMD python3 -m uvicorn app.main:app --host ${HOST:-0.0.0.0} --port ${BACKEND_PORT_INTERNAL:-8000}
