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

## After (CORE-04, v2 multi-stage, non-root)

Not measured yet. Re-run the same commands on the same machine, and on the EC2 host, and add the columns here.

Note: Ahmed's report quotes 1.71 GB for his single-stage image; this baseline is 258 MB. His Dockerfile was a scratch file and is not the one compared here.
