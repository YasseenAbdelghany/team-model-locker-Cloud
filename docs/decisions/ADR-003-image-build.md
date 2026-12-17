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
| A · Single-stage `python:3.12`, `COPY . .` then `pip install`, root | The common first Dockerfile. |
| B · Multi-stage on `python:3.12-slim`: dependencies installed in a build stage from `requirements.txt` alone, only `src/` copied into the final stage, user uid 10001 | What CORE-04 asks for. |
| C · Like B on `python:3.12-alpine` | Smallest base. |

## Criteria

Image size (pulled again on a fresh instance after a lab reset), rebuild time while developing, attack surface and privileges, compatibility with binary wheels.

## Evidence

Method: both Dockerfiles in [`measurements/`](measurements/), built from this repository's `app/` (B-01/APP-02a code, `requirements.txt` pinned) on a 4 vCPU x86_64 Linux machine with Docker 29.9.3. Base images already pulled; build cache pruned before each cold build; 3 runs each. "Code-only change" appends a comment to `src/locker/__init__.py`. Raw output: [`measurements/2026-12-17_adr-003-image-build_ahmed.txt`](measurements/2026-12-17_adr-003-image-build_ahmed.txt).

| Criterion | A · single-stage | B · multi-stage slim | Type |
|---|---|---|---|
| Image size | 1.71 GB | **250 MB** (6.8× smaller) | **measured** |
| Cold build, mean of 3 | 32.7 s | 14.9 s | **measured** |
| Rebuild after a code-only change, mean of 3 | 11.6 s (dependency layer invalidated by `COPY . .`) | **0.47 s** (dependency layer cached) | **measured** |
| Runs as | uid 0 (root) | uid 10001 (`app`) | **measured** (`docker run --rm --entrypoint id`) |
| Packages that can carry CVEs | Full Debian with compilers | Slim Debian, no compilers in the final image | source (2), opinion |
| C · Alpine | not built: psycopg and uvicorn's extras rely on manylinux (glibc) wheels; musl would force source builds | | source (3), opinion |

**Second measurement, on the deployment host.** A above compares against a naive full-Debian single-stage image. The repository's own baseline (`app/Dockerfile.single-stage`, already on `slim` with requirements copied first) was also built back to back with the final multi-stage Dockerfile on `tml-app` (t3.small, Docker 25.0.14), `--no-cache`, one run each ([details](measurements/docker-build.md#after-core-04-v2-multi-stage-non-root--measured-on-the-ec2-host)):

| Criterion | Slim single-stage (root) | Final multi-stage (non-root) | Type |
|---|---|---|---|
| Image size | 204 MB | **194 MB** (−4.9 %) | **measured** |
| Cold build | 15.4 s | 18.1 s | **measured** |
| Runs as | uid 0 | **uid 10001** | **measured** |

Most of the size win in the first table comes from the `slim` base and from not copying the whole build context; once those are in place, multi-stage adds a further 10 MB (pip, setuptools, wheel and byte-code caches left behind) and, more importantly, removes root and packaging tools from the runtime image.

## Sources

1. Docker, *Multi-stage builds*, https://docs.docker.com/build/building/multi-stage/
2. Docker, *Building best practices*, https://docs.docker.com/build/building/best-practices/
3. Python Packaging, *manylinux and musllinux platform tags*, https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/

## Choice and justification

**B.** Seven times less to pull on every fresh instance, near-instant rebuilds during the demo, and no root process in the container, for a few extra lines.

## Limitations

- Measured on a build machine, not on the t3.small; CORE-04 (#12) should repeat the run with the team's final `app/Dockerfile` on EC2 and add a column here.
- The measurement Dockerfiles mount the build machine's proxy CA as a BuildKit secret (no extra layer); the team's Dockerfile does not need that line.
- A dependency without a prebuilt wheel would need build tools in the build stage only.
