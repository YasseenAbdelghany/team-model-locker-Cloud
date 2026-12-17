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

## Local supplement (CORE-04, multi-stage, non-root) · Docker Desktop, not EC2


Two sessions on the same laptop as the baseline. They used different versions of the app and of the multi-stage Dockerfile, so compare the columns **within** a table, not between tables.

### A · Merged stack (`main` at `89e2198`)

`app/Dockerfile.single-stage` against `app/Dockerfile`, same `app/` source, now including boto3. Rebuild: one comment line appended to `app/src/locker/__init__.py`, build with cache, runs alternated between the two images, no containers running. Raw output: [2026-12-17_docker-build-merged_arsany.txt](2026-12-17_docker-build-merged_arsany.txt).

| Measure | Single-stage, root | Multi-stage, non-root |
|---|---|---|
| Image size (`docker image inspect`) | 316,181,646 bytes | **300,040,617 bytes** (16.1 MB, 5.1 % smaller) |
| Rebuild after a one-line change, 3 runs | 2.85 / 2.66 / 2.46 s (mean 2.66 s) | 2.43 / 2.18 / 2.22 s (mean 2.28 s) |
| Cold build (`--no-cache`) | not measured, see below | not measured, see below |
| Runs as | `uid=0(root)` | `uid=10001(app)` |

**Cold build not measured.** One attempt was abandoned: the first single-stage build failed in `pip install` and the first multi-stage build took 94.6 s, against about 20 s in session B. The same 13.9 MB wheel then took between 5.7 s and 25.2 s to download, so the result would have described the network, not the Dockerfiles. The EC2 cold builds above (15.4 s and 18.1 s) were measured since.

### B · Earlier CORE-04 draft (branch `docker/12-multistage-caddy`, not merged)

The draft multi-stage Dockerfile from PR #35 and the app code of `feat/20-runs-validation` (no boto3). Both images built back to back, 3 runs each.

| Measure | Single-stage, root | Multi-stage, non-root (draft) |
|---|---|---|
| Image size | 258,204,381 bytes | 258,287,334 bytes |
| Cold build (`--no-cache`) | 19.0 / 19.1 / 17.6 s | 21.4 / 20.4 / 19.8 s |
| Rebuild after a one-line change | 3.12 / 2.22 / 3.01 s | 3.46 / 2.61 / 3.19 s |

### What the numbers say

- **Size: a small gain.** Every dependency installs from a prebuilt wheel, so there is no compiler to leave behind in the builder stage. The merged Dockerfile also strips `__pycache__` from the virtualenv, which the draft did not.
- **Build time: no meaningful difference.** Both Dockerfiles copy `requirements.txt` before the source, so a code change reuses the dependency layer in both.
- **Security is the main gain.** The process is not root and cannot write to `/app`, and the image carries its own health check.
- **pip is still in the final image.** It is removed from the virtualenv, but `python:3.12.15-slim-bookworm` ships its own copy at `/usr/local/bin/pip`.
- ADR-003 reports 1.71 GB to 250 MB. Its "before" image uses the full `python:3.12` base and `COPY . .`, so that gain comes mostly from the slim base and the layer order, not from the extra stage alone.

These local figures supplement the EC2 pair above, which is the result of record. The pip point: build time removes pip from the virtualenv only; at runtime the base image's `/usr/local/bin/pip` is still on `PATH` ([evidence, local](../../evidence/T2/2026-12-18_pip-in-final-image-local_arsany.txt) — the file is added in PR #42).
