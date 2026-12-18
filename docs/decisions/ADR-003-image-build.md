# ADR-003 · Multi-stage, slim, non-root API image

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-12-17 |
| **Author** | Ahmed Khaled Ahmed |
| **Reviewed by** | Arsany (Docker) · pending, comment on #9 |

## Decision question

How should the API image be built: single-stage or multi-stage, full, slim or Alpine base, root or non-root?

## Alternatives

| Option | Fair description |
|---|---|
| A · Single-stage on the full `python:3.12` image, `COPY . .` then `pip install`, root | The common first Dockerfile. |
| A′ · Single-stage on `python:3.12-slim-bookworm`, requirements copied first, root | The team's B-04 baseline, `app/Dockerfile.single-stage` (Arsany). |
| B · Multi-stage on `python:3.12.15-slim-bookworm`: dependencies in a builder virtualenv, pip/setuptools removed, only the venv and `src/` in the final stage, uid 10001 | The team's CORE-04 image, `app/Dockerfile` (#12). |
| C · Like B on `python:3.12-alpine` | Smallest base. |

## Criteria

Image size (pulled again on a fresh instance after a lab reset), rebuild time while developing, attack surface and privileges, compatibility with binary wheels.

## Evidence

Two measurement rounds on the same 4 vCPU x86_64 Linux machine (Docker 29.9.3, base images pre-pulled, build cache pruned before each cold build, 3 runs each; "code-only change" appends a comment to `src/locker/__init__.py`). The only edit to any Dockerfile is a BuildKit secret mount of the build machine's proxy CA on the `pip install` line, which adds no layer.

**Round 2, the team's real Dockerfiles** (A′ vs B, app code on `main` @ 89e2198, which includes `boto3`). Raw output: [`measurements/2026-12-17_adr-003-team-dockerfiles_ahmed.txt`](measurements/2026-12-17_adr-003-team-dockerfiles_ahmed.txt).

| Criterion | A′ · single-stage slim, root | B · multi-stage slim, non-root | Type |
|---|---|---|---|
| Image size | 316 MB | 300 MB (5 % smaller: no pip, setuptools, wheel or byte-code caches in the virtualenv) | **measured** |
| Cold build, mean of 3 | 17.0 s | 18.5 s | **measured** |
| Rebuild after a code-only change, mean of 3 | 0.34 s | 0.35 s (both copy `requirements.txt` before `src/`, so the dependency layer stays cached) | **measured** |
| Runs as | uid 0 (root) | uid 10001 (`app`), code tree owned by root | **measured** (`docker run --rm --entrypoint id`) |

**Round 1, base image and layer order** (A vs a multi-stage slim image, on the B-01/APP-02a code before `boto3`). Raw output: [`measurements/2026-12-17_adr-003-image-build_ahmed.txt`](measurements/2026-12-17_adr-003-image-build_ahmed.txt), Dockerfiles in [`measurements/`](measurements/).

| Criterion | A · single-stage full `python:3.12`, `COPY . .` | Multi-stage slim | Type |
|---|---|---|---|
| Image size | 1.71 GB | 250 MB | **measured** |
| Rebuild after a code-only change, mean of 3 | 11.6 s (dependency layer invalidated by `COPY . .`) | 0.47 s | **measured** |

Reading both rounds together: almost all of the size gain comes from the **slim base**, and almost all of the rebuild gain comes from **copying `requirements.txt` before the code**. The team's baseline A′ already does both, so the extra step from A′ to B is small in size and time. What B adds is mostly **security**: no root process and no package tools in the final image. Round 1 should not be quoted as "single-stage vs multi-stage". It measures the base image and the layer order.

Arsany's own baseline for A′ on his Windows laptop is 258 MB and a 23.1 s cold build ([`measurements/docker-build.md`](measurements/docker-build.md)). The size differs from 316 MB here because his run used the code before `boto3` was added.

| Other criteria | | | Type |
|---|---|---|---|
| Packages that can carry CVEs | Full Debian with compilers (A) vs slim Debian without compilers (A′, B) | | source (2), opinion |
| C · Alpine | not built: psycopg and uvicorn's extras rely on manylinux (glibc) wheels; musl would force source builds | | source (3), opinion |

**Second measurement, on the deployment host.** A above compares against a naive full-Debian single-stage image. The repository's own baseline (`app/Dockerfile.single-stage`, already on `slim` with requirements copied first) was also built back to back with the final multi-stage Dockerfile on `tml-app` (t3.small, Docker 25.0.14), `--no-cache`, one run each ([details](measurements/docker-build.md#after-core-04-v2-multi-stage-non-root--measured-on-the-ec2-host)):

| Criterion | Slim single-stage (root) | Final multi-stage (non-root) | Type |
|---|---|---|---|
| Image size | 204 MB | **194 MB** (−4.9 %) | **measured** |
| Cold build | 15.4 s | 18.1 s | **measured** |
| Runs as | uid 0 | **uid 10001** | **measured** |

Most of the size win in the first table comes from the `slim` base and from not copying the whole build context; once those are in place, multi-stage adds a further 10 MB (pip, setuptools, wheel and byte-code caches left behind) and, more importantly, removes root and the packaging tools from the app's virtualenv. The base image still ships its own pip at `/usr/local/bin/pip` (found in PR #42); uid 10001 cannot use it to change system packages.

## Sources

1. Docker, *Multi-stage builds*, https://docs.docker.com/build/building/multi-stage/
2. Docker, *Building best practices*, https://docs.docker.com/build/building/best-practices/
3. Python Packaging, *manylinux and musllinux platform tags*, https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/

## Choice and justification

**B**, the team's CORE-04 image. Its measured advantage over the slim single-stage baseline is that it does not run as root and ships no package tools, for the same rebuild time and a slightly smaller image. The big wins, a slim base and requirements copied before the code, are kept from the baseline; the full-image pattern A is rejected (1.71 GB, 11.6 s rebuilds).

## Limitations

- Measured on a build machine, not on the t3.small. Arsany (CORE-04, #12) should repeat round 2 on the EC2 host and add a column here.
- The measured Dockerfiles mount the build machine's proxy CA as a BuildKit secret (no extra layer); the team's Dockerfiles do not need that line.
- Sizes are the uncompressed image size; the compressed pull size is smaller for both.
- A dependency without a prebuilt wheel would need build tools in the build stage only.
