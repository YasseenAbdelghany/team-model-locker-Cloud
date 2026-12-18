#!/usr/bin/env python3
"""Upload one file as a new artifact version: Workflow 1, steps 1 to 4 (APP-01b #18).

Asks the API for a presigned URL, sends the bytes straight to S3, then commits the exact S3 version.
Run it twice with the same --name and different contents to get v1 and v2. Synthetic data only.

Usage    MEMBER_TOKEN=... python scripts/demo/upload_artifact.py dataset reviews.csv \\
             --name sentiment-reviews --base-url https://<host>
         Add --insecure for a local stack, where Caddy uses its own certificate authority.
Needs    Python 3.10+, standard library only. The token is read from MEMBER_TOKEN, never from an argument.
Exit     0 committed · 1 usage or connection error · 2 refused by the API or S3
"""
import argparse
import hashlib
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

TIMEOUT_SECONDS = 60


class Refused(Exception):
    """The API or S3 answered, but not with success."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def send(request: urllib.request.Request, context: ssl.SSLContext | None, step: str):
    """Returns (headers, body). Error messages never include the URL: a presigned one grants access."""
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=context) as resp:
            return resp.headers, resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read()
        try:
            detail = json.loads(body)["detail"]
        except (ValueError, KeyError, TypeError):
            detail = exc.reason
        raise Refused(f"{step}: HTTP {exc.code}: {detail}") from None


def call_api(url: str, token: str, payload: dict, context: ssl.SSLContext | None, step: str) -> dict:
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return json.loads(send(request, context, step)[1])


def upload(base_url: str, token: str, kind: str, name: str, path: Path,
           context: ssl.SSLContext | None = None) -> dict:
    """Runs the whole flow and returns the committed version record."""
    size, checksum = path.stat().st_size, sha256_file(path)
    print(f"file       {path.name}  {size} bytes  sha256 {checksum}")

    pending = call_api(f"{base_url}/artifact-versions", token, {
        "kind": kind, "name": name, "filename": path.name, "size_bytes": size, "sha256": checksum},
        context, "register")
    print(f"pending    {kind} {name} v{pending['version']}  id {pending['id']}")

    with path.open("rb") as f:  # streamed; the API token is not sent to S3
        put = urllib.request.Request(pending["upload_url"], data=f, method="PUT", headers={
            "Content-Length": str(size), "Content-Type": "application/octet-stream"})
        headers, _ = send(put, None, "upload to S3")
    s3_version = headers.get("x-amz-version-id")
    if not s3_version:
        raise Refused("upload to S3: no x-amz-version-id returned; is versioning enabled on the bucket?")
    print(f"uploaded   S3 version {s3_version}")

    committed = call_api(f"{base_url}/artifact-versions/{pending['id']}/commit", token,
                         {"s3_version_id": s3_version}, context, "commit")
    print(f"{committed['status']}  v{committed['version']}  at {committed['committed_at']}")
    return committed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upload one file as a new artifact version.")
    parser.add_argument("kind", choices=["dataset", "checkpoint"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--name", required=True, help="artifact name; reuse it to add a version")
    parser.add_argument("--base-url", default=os.getenv("BASE_URL", "https://localhost"))
    parser.add_argument("--insecure", action="store_true", help="skip API certificate checks (local stack only)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits 2, which means "refused" here
        return 1 if exc.code else 0

    token = os.getenv("MEMBER_TOKEN")
    if not token:
        print("error: set MEMBER_TOKEN to your API token", file=sys.stderr)
        return 1
    if not args.file.is_file():
        print(f"error: {args.file} is not a file", file=sys.stderr)
        return 1
    context = ssl._create_unverified_context() if args.insecure else None
    try:
        upload(args.base_url.rstrip("/"), token, args.kind, args.name, args.file, context)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:  # includes URLError, timeouts and certificate errors
        print(f"error: {getattr(exc, 'reason', exc)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
