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

## After (CORE-04, v2 multi-stage, non-root) - local measurement

- Image: `tml-api:v2-multi`, `app/Dockerfile` (builder stage with a virtualenv, runtime stage with only the venv and the source, user `app` UID 10001, `HEALTHCHECK`, pip removed from the shipped venv). Baseline is built from `app/Dockerfile.baseline` with `docker build -f app/Dockerfile.baseline`.
- Same machine, method and app code (`origin/feat/20-runs-validation`) as the baseline. Both images were built back to back in one session.
- Warm rebuild: append one comment line to `app/src/locker/__init__.py`, build with cache, 3 runs per image (reverted afterwards).

| Measure | v1 single-stage, root | v2 multi-stage, non-root |
|---|---|---|
| Image size | 258,204,381 bytes (258 MB) | 258,287,334 bytes (258 MB) |
| Cold build (`--no-cache`), 3 runs | 19.0 / 19.1 / 17.6 s | 21.4 / 20.4 / 19.8 s |
| Warm rebuild after 1-line change, 3 runs | 3.12 / 2.22 / 3.01 s | 3.46 / 2.61 / 3.19 s |
| Runs as | root (uid 0) | `app` (uid 10001), `/app` not writable |
| Health check in the image | no | yes |
| pip shipped in the runtime venv | n/a (system pip) | no |

Earlier baseline session (same method, before the app code existed on `main`): cold 25.4 / 20.0 / 23.9 s, warm 2.8 s. Differences of a few seconds between sessions are machine noise.

### What the numbers say

- **Size and build time did not improve** for this application. All dependencies install from prebuilt wheels, so there is no compiler or build toolchain to leave behind in the builder stage. A first version of the multi-stage image was 276 MB, 17 MB larger than the baseline, because the venv carried its own copy of pip (13 MB); removing it brought the image to parity.
- **What did improve is the security posture**: the process no longer runs as root, the application directory is read-only for it, pip is not available inside the running container, and the health check travels with the image.
- Ahmed's report quotes 1.71 GB to 250 MB for his scratch files. That comparison used a different, much larger base for the "before" image and should not be mixed with these numbers.
- Multi-stage builds would pay off in size once a dependency needs compiling (for example a package without a wheel), because the compiler would stay in the builder stage. That is the argument to make in ADR-003, together with the non-root result.

Not measured: the same commands on the EC2 host (to do in CORE-04 on the instance).
