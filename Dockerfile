# Single container: Python watcher + API on $PORT, serving the statically exported web app.
# Used for Hugging Face Spaces (Docker SDK), but runs anywhere: docker run -p 7860:7860 worldwatch

FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN WW_STATIC_EXPORT=1 npm run build

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH HF_HOME=/home/user/.cache/huggingface \
    WW_DATA_DIR=/home/user/data PYTHONUNBUFFERED=1 PORT=7860
WORKDIR /home/user/app

COPY --chown=user watcher/requirements.txt watcher/requirements.txt
RUN pip install --no-cache-dir --user -r watcher/requirements.txt

COPY --chown=user watcher/ watcher/
COPY --chown=user --from=web /web/out web/out

# Bake model weights into the image so the first check doesn't wait for downloads.
WORKDIR /home/user/app/watcher
RUN python -c "from worldwatch.detect import Detector; Detector()"

EXPOSE 7860
CMD ["sh", "-c", "exec python -m worldwatch serve --host 0.0.0.0 --port ${PORT}"]
