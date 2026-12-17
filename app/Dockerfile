# Team Model Locker API image (CORE-04, #12): multi-stage build, runs as a non-root user.
#
# Improvements over the single-stage baseline (app/Dockerfile.single-stage), measured in
# docs/decisions/measurements/docker-build.md:
#   1. Multi-stage: dependencies are installed into a virtualenv in a builder stage; the runtime stage copies
#      only that venv and the source. pip, setuptools, wheel and byte-code caches never reach the final image.
#   2. Non-root: the API runs as uid 10001 with a read-only code tree, so a compromised process cannot modify
#      the application or write outside its own temp space.
#   3. Health check built into the image, and pinned base image tags for reproducible builds.

ARG PYTHON_IMAGE=python:3.12.15-slim-bookworm

FROM ${PYTHON_IMAGE} AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
# Requirements first: this layer is reused until requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt \
 && pip uninstall -y pip setuptools wheel \
 && find /opt/venv -name '__pycache__' -prune -exec rm -rf {} +

FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PATH=/opt/venv/bin:$PATH
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
# Code stays owned by root: the app user can read and run it, not change it.
COPY src/ ./src/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"]
CMD ["uvicorn", "locker.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
