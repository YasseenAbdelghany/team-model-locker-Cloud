# Production image (CORE-04): multi-stage, non-root, health check.
# The single-stage root baseline it is measured against is app/Dockerfile.baseline.

# ---- builder: installs dependencies into a virtualenv ----
FROM python:3.12-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# requirements first so this layer is cached until they change
COPY requirements.txt .
# pip is not needed at runtime, so drop the venv's copy from what gets shipped
RUN pip install -r requirements.txt && pip uninstall -y pip

# ---- runtime: only the virtualenv and the source ----
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PATH="/opt/venv/bin:$PATH"

# unprivileged user, no home directory, no login shell
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app src/ ./src/

USER app
EXPOSE 8000

# slim images have no curl, so the check uses Python
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"]

CMD ["uvicorn", "locker.main:app", "--host", "0.0.0.0", "--port", "8000"]
