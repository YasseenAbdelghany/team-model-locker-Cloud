# Docker image measurements

Baseline ("before") for ADR-003. CORE-04 adds the multi-stage, non-root "after" column using the same method.

## Method

- Image: `tml-api:v1-single`, `app/Dockerfile` (single-stage, runs as root, `python:3.12-slim-bookworm`).
- App code: `origin/feat/3-runs-api` (Ahmed, B-01) merged on a throwaway local branch.
- Machine: Windows 11 laptop, Docker Desktop (Engine 29.9.3, Compose 5.7.0), warm base-image cache, home network.
- Cold build: `docker build --no-cache -q -t tml-api:v1-single ./app`, wall-clock time, 3 runs.
- Size: `docker image ls` / `docker image inspect`.
- Warm rebuild: build with cache after appending one comment line to `app/src/locker/__init__.py`, 1 run (reverted afterwards).

## Results (v1, single-stage, root)

| Measure | Run 1 | Run 2 | Run 3 | Notes |
|---|---|---|---|---|
| Cold build (`--no-cache`) | 25.4 s | 20.0 s | 23.9 s | mean 23.1 s |
| Image size | 258 MB (258,198,422 bytes) | | | |
| Warm rebuild after 1-line code change | 2.8 s | | | single run |
| Runs as | root (`uid=0`) | | | `docker run --entrypoint id` |

## After (CORE-04, v2 multi-stage, non-root) · measured on the EC2 host

Same commands for both images, on `tml-app` (t3.small, Amazon Linux 2023, Docker 25.0.14), back to back, base image `python:3.12.15-slim-bookworm` already pulled, `--no-cache` so every dependency is reinstalled. One run each ([screenshot](2026-12-17_image-build-ec2_yasseen.png)):

```bash
time docker build -q --no-cache -f app/Dockerfile.single-stage -t tml-api:v1 ./app
time docker build -q --no-cache -t tml-api:v2 ./app
docker image ls tml-api
```

| Measure | v1 single-stage, root | v2 multi-stage, non-root | Change | Type |
|---|---|---|---|---|
| Image size | 204 MB | **194 MB** | −10 MB (−4.9 %) | measured |
| Cold build (`--no-cache`) | 15.4 s | 18.1 s | +2.7 s (one extra stage and venv copy) | measured |
| Runs as | root (uid 0) | **uid 10001**, code tree read-only | privilege removed | measured (`docker compose exec api id`) |
| pip / setuptools / wheel in the final image | present | **absent** | smaller attack surface | measured (removed in the builder stage) |
| Health check | in Compose only | **built into the image** | portable | — |

Reading: the multi-stage build buys a smaller, non-root image with no packaging tools at runtime for a few extra seconds on a cold build. Warm rebuilds are unchanged because both Dockerfiles copy `requirements.txt` before the code. The size gain is modest because `slim` is already small and every dependency ships as a wheel (nothing is compiled), which is the limitation recorded in ADR-003.

The local Windows baseline above (258 MB) and the EC2 figure (204 MB) are not comparable: they come from different Docker versions and image stores (Docker Desktop vs Docker Engine 25) and different requirement sets. Only the EC2 pair, built back to back on the same host, is compared like for like.

Note: Ahmed's report quotes 1.71 GB for his single-stage image; this baseline is 258 MB. His Dockerfile was a scratch file and is not the one compared here.
