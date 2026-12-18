"""Demo upload client (APP-01b #18) against a small fake API and S3. No AWS account or network needed.

    cd app && pytest tests_unit
"""
import hashlib
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "demo" / "upload_artifact.py"
spec = importlib.util.spec_from_file_location("upload_artifact", SCRIPT)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

DATA = b"id,text,label\n1,good,1\n"
SIGNATURE = "X-Amz-Signature=test-only"


@pytest.fixture
def server(monkeypatch):
    """Records every request; `s3_version` and `commit` control the answers."""
    state = {"requests": [], "s3_version": "s3-v1", "commit": (200, None)}

    class Handler(BaseHTTPRequestHandler):
        def _handle(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            state["requests"].append((self.command, self.path, dict(self.headers), body))
            if self.command == "PUT":
                self.send_response(200)
                if state["s3_version"]:
                    self.send_header("x-amz-version-id", state["s3_version"])
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path.endswith("/commit"):
                code, payload = state["commit"]
                payload = payload or {"status": "committed", "version": 1, "committed_at": "now"}
            else:
                code, payload = 201, {"id": "abc", "version": 1, "upload_url": f"{state['url']}/s3/key?{SIGNATURE}"}
            data = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_POST = do_PUT = _handle

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    state["url"] = f"http://127.0.0.1:{httpd.server_port}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("MEMBER_TOKEN", "test-token")
    yield state
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def sample(tmp_path):
    path = tmp_path / "reviews.csv"
    path.write_bytes(DATA)
    return path


def run(server, path) -> int:
    return client.main(["dataset", str(path), "--name", "reviews", "--base-url", server["url"]])


def test_registers_uploads_and_commits_the_exact_s3_version(server, sample, capsys):
    assert run(server, sample) == 0
    register, put, commit = server["requests"]
    assert json.loads(register[3]) == {"kind": "dataset", "name": "reviews", "filename": "reviews.csv",
                                       "size_bytes": len(DATA), "sha256": hashlib.sha256(DATA).hexdigest()}
    assert put[0] == "PUT" and put[3] == DATA
    assert commit[1] == "/artifact-versions/abc/commit" and json.loads(commit[3]) == {"s3_version_id": "s3-v1"}
    assert register[2]["Authorization"] == commit[2]["Authorization"] == "Bearer test-token"
    assert "Authorization" not in put[2], "the API token must never reach S3"
    out = "".join(capsys.readouterr())
    assert "test-token" not in out and SIGNATURE not in out


def test_failed_verification_exits_2_with_the_reason(server, sample, capsys):
    server["commit"] = (409, {"detail": "verification failed: checksum mismatch"})
    assert run(server, sample) == 2
    assert "checksum mismatch" in capsys.readouterr().err


def test_unversioned_bucket_is_reported_and_not_committed(server, sample, capsys):
    server["s3_version"] = None
    assert run(server, sample) == 2
    assert "versioning" in capsys.readouterr().err
    assert len(server["requests"]) == 2


def test_usage_errors_exit_1_without_any_request(server, sample, monkeypatch):
    assert run(server, sample.parent / "missing.csv") == 1
    assert client.main(["model", str(sample), "--name", "reviews"]) == 1
    monkeypatch.delenv("MEMBER_TOKEN")
    assert run(server, sample) == 1
    assert server["requests"] == []


def test_unreachable_api_exits_1(sample, monkeypatch):
    monkeypatch.setenv("MEMBER_TOKEN", "test-token")
    assert client.main(["dataset", str(sample), "--name", "reviews", "--base-url", "http://127.0.0.1:1"]) == 1
