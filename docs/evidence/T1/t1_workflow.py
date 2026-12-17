"""T1 rehearsal and run: Workflow 1 + 2 end to end through the public endpoint, then the run id to trace.

Uploads one synthetic dataset and one synthetic checkpoint through presigned PUT URLs, commits both
exact S3 versions, records a run on them, and reads the run back. Standard library only.

    export TML_URL=https://<ec2-dns-name>      # or http://localhost for a local rehearsal
    export TML_TOKEN=<member or lead token>   # from the EC2 .env, never committed
    python docs/evidence/T1/t1_workflow.py | tee docs/evidence/T1/<date>_workflow_<member>.txt

Then trace the printed run id on the EC2 host (see README.md in this folder).
Presigned URLs are printed without their query string, so the output is safe to commit.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = os.environ["TML_URL"].rstrip("/")
TOKEN = os.environ["TML_TOKEN"]


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def show(label: str, status: int, payload: dict) -> None:
    safe = dict(payload)
    if "upload_url" in safe:
        safe["upload_url"] = safe["upload_url"].split("?")[0] + "?<signature removed>"
    print(f"\n$ {label}\nHTTP {status}\n{json.dumps(safe, indent=2)}")


def upload(kind: str, name: str, filename: str, content: bytes) -> str:
    body = {"kind": kind, "name": name, "filename": filename,
            "size_bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    status, created = call("POST", "/artifact-versions", body)
    show(f"POST /artifact-versions ({kind} {name}/{filename}, {len(content)} bytes)", status, created)
    if status != 201:
        sys.exit("create failed")
    # An explicit binary type: without it urllib sends a form content type, which some S3-compatible servers parse as a form.
    put = urllib.request.Request(created["upload_url"], data=content, method="PUT",
                                 headers={"Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(put, timeout=60) as resp:
        s3_version = resp.headers["x-amz-version-id"]
        print(f"\n$ PUT <presigned upload_url>\nHTTP {resp.status}  x-amz-version-id: {s3_version}")
    status, committed = call("POST", f"/artifact-versions/{created['id']}/commit", {"s3_version_id": s3_version})
    show(f"POST /artifact-versions/{created['id']}/commit", status, committed)
    if status != 200 or committed.get("status") != "committed":
        sys.exit("commit failed")
    return created["id"]


def main() -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"# T1 workflow against {BASE} at {stamp}. Synthetic data only.")
    with urllib.request.urlopen(BASE + "/health", timeout=10) as resp:
        print(f"\n$ GET /health\nHTTP {resp.status} {resp.read().decode()}")
    dataset = b"text,label\nthe film was great,1\nthe plot was dull,0\n" + f"# t1 {stamp}\n".encode()
    checkpoint = b"SYNTHETIC-CHECKPOINT " + stamp.encode() + b" " + b"0" * 512
    dv = upload("dataset", "t1-reviews", "reviews.csv", dataset)
    cv = upload("checkpoint", "t1-model", "model.bin", checkpoint)
    run = {"name": f"t1-{stamp}", "dataset_version_id": dv, "checkpoint_version_id": cv,
           "metrics": {"f1": 0.91, "accuracy": 0.93}}
    status, created = call("POST", "/runs", run)
    show("POST /runs", status, created)
    if status != 201:
        sys.exit("run failed")
    status, fetched = call("GET", f"/runs/{created['id']}")
    show(f"GET /runs/{created['id']}", status, fetched)
    print(f"\nRUN_ID={created['id']}")


if __name__ == "__main__":
    main()
