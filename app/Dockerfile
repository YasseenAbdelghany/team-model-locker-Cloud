# Initial image (B-04): single-stage, runs as root.
# Kept on purpose as the "before" for the measured comparison in CORE-04,
# which replaces it with a multi-stage, non-root build.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# Dependencies first so this layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

EXPOSE 8000

CMD ["uvicorn", "locker.main:app", "--host", "0.0.0.0", "--port", "8000"]
