from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .pipeline import ShoppingPipeline
from .pob import PobInputError

WEB_DIR = Path(__file__).with_name("web")
MAX_BODY_BYTES = 1_000_000


class AppHandler(BaseHTTPRequestHandler):
    pipeline = ShoppingPipeline()

    server_version = "pob2shopper/0.1"

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._send_html(HTTPStatus.OK, (WEB_DIR / "index.html").read_bytes())
            return
        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "llm_tokens": 0, "engine": "deterministic"},
            )
            return
        if path == "/api/example":
            self._send_json(
                HTTPStatus.OK,
                {
                    "source": "https://pobb.in/kWmATsVFYWOP",
                    "label": "Ice Shot 300D verified example",
                },
            )
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/analyze":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY_BYTES:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            source = str(payload.get("source", "")).strip()
            if not source:
                raise ValueError("POB source is required")
            result = self.pipeline.analyze(source)
            self._send_json(HTTPStatus.OK, result)
        except PobInputError as exc:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {
                    "error": str(exc),
                    "llm_tokens": 0,
                },
            )

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[web] {self.address_string()} {fmt % args}")


def serve(*, host: str = "127.0.0.1", port: int = 8877) -> None:
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"pob2shopper running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
