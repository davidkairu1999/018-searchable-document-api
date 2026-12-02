"""Exercise an installed service over owned loopback HTTP using synthetic data."""

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def demonstrate(python: Path, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    qa = root / ".qa"
    qa.mkdir(exist_ok=True)
    lines = [
        "PROJECT 018 — ACTUAL INSTALLED SYNTHETIC HTTP DEMONSTRATION",
        "Loopback only. UTC timestamps are actual observations, not benchmarks.",
        "",
    ]
    with tempfile.TemporaryDirectory(prefix="smoke-", dir=qa) as temporary:
        database = Path(temporary) / "documents.sqlite3"
        subprocess.run(
            [
                str(python),
                "-I",
                "-m",
                "document_api",
                "init-db",
                "--database",
                str(database),
            ],
            cwd=root.parent,
            check=True,
            capture_output=True,
        )
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen(
            [
                str(python),
                "-I",
                "-m",
                "document_api",
                "serve",
                "--database",
                str(database),
                "--port",
                str(port),
            ],
            cwd=root.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def request(method, path, expected, payload=None, record=True):
            data = json.dumps(payload).encode() if payload is not None else None
            req = urllib.request.Request(
                base + path,
                data=data,
                method=method,
                headers={"Content-Type": "application/json"},
            )
            try:
                response = opener.open(req, timeout=2)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status, body = response.status, response.read(65536)
            assert status == expected, (method, path, status)
            result = json.loads(body) if body else None
            if record:
                lines.extend(
                    [
                        f"{method} {path}"
                        + (" " + json.dumps(payload) if payload is not None else ""),
                        f"HTTP {status}",
                        json.dumps(result, ensure_ascii=False, sort_keys=True)
                        if result is not None
                        else "(empty body)",
                        "",
                    ]
                )
            return result

        try:
            deadline = time.monotonic() + 10
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Synthetic server exited before readiness.")
                try:
                    request("GET", "/health", 200, record=False)
                    break
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Synthetic server did not become ready."
                        ) from None
                    time.sleep(0.03)
            assert request("GET", "/health", 200) == {"status": "ok"}
            document = request(
                "POST",
                "/documents",
                201,
                {
                    "title": "SQLite transactions",
                    "body": "Atomic updates keep documents and indexes consistent.",
                    "tags": [" Backend ", "sqlite", "backend"],
                },
            )
            ident = document["id"]
            assert document["tags"] == ["backend", "sqlite"]
            assert request("GET", f"/documents/{ident}", 200, record=False) == document
            request(
                "POST",
                "/documents",
                201,
                {
                    "title": "Gateway notes",
                    "body": "Café notes about bounded upstream requests.",
                    "tags": ["network"],
                },
                record=False,
            )
            hits = request(
                "GET", "/search?q=SQLITE%20transactions&tag=backend&limit=1", 200
            )
            assert hits["total"] == 1 and hits["items"][0]["id"] == ident
            assert len(hits["items"][0]["excerpt"]) <= 240
            assert request("GET", "/search?q=cafe", 200)["total"] == 1
            patched = request(
                "PATCH",
                f"/documents/{ident}",
                200,
                {
                    "title": "Queue processing",
                    "body": "Revised notes about durable queues.",
                    "tags": ["queue"],
                },
            )
            assert request("GET", "/search?q=sqlite", 200)["total"] == 0
            hits = request("GET", "/search?q=durable%20queues&tag=queue", 200)
            assert hits["total"] == 1 and hits["items"][0]["id"] == ident
            noop = request(
                "PATCH",
                f"/documents/{ident}",
                200,
                {"body": "Revised notes about durable queues."},
                record=False,
            )
            assert noop["updated_at"] == patched["updated_at"]
            assert (
                request("GET", "/search?q=durable%20OR%20queues", 200, record=False)[
                    "total"
                ]
                == 0
            )
            request("GET", "/search?q=%22durable%20queues%22", 422)
            request("POST", "/documents", 422, {"title": "Empty example", "body": ""})
            request("DELETE", f"/documents/{ident}", 204)
            assert request("GET", "/search?q=durable", 200)["total"] == 0
            request("GET", f"/documents/{ident}", 404)
            request("GET", "/openapi.json", 200, record=False)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if process.stderr:
                process.stderr.close()
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        "PASS: installed loopback document CRUD, FTS5 keywords, diacritic matching, "
        "tag filtering, index updates/deletion and invalid query outcomes"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--output", type=Path, default=Path(".qa/demo.txt"))
    args = parser.parse_args()
    demonstrate(args.python.absolute(), args.output.absolute())
