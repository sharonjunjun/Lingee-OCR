#!/usr/bin/env python3
"""Lingee-OCR v1.1 request router.

The OXR parsing API talks to a single vLLM endpoint. This router listens on that endpoint and forwards each
recognition request to one of three vLLM servers, chosen by the prompt:
  formula prompt -> formula weights; table prompt -> table weights;
  everything else (text, reading order, code, chemical structure, ...) -> text weights.
GET requests (/v1/models, ...) go to the text weights. Standard library only.

Environment: LG2_PORT (listen port), LG2_PAGE_URL, LG2_FORMULA_URL, LG2_TABLE_URL (e.g. http://127.0.0.1:18531).
GET /lg2/stats returns per-route request counts.
"""
import collections
import http.client
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

# Identical to the constants in OXR oxr/model/prompts.py
FORMULA_PROMPT = "Recognize the formula of the image into KaTex format."
TABLE_PROMPT = "Recognize the table of the image into html format."
BY_PROMPT = {FORMULA_PROMPT: "formula", TABLE_PROMPT: "table"}

BACKENDS = {k: urlsplit(os.environ[f"LG2_{k.upper()}_URL"]) for k in ("page", "formula", "table")}
COUNTS = collections.Counter()
LOCK = threading.Lock()
_LOCAL = threading.local()


def route(body):
    """Route to formula / table weights when the text part of the last message is exactly that prompt."""
    try:
        msgs = json.loads(body).get("messages") or []
        content = msgs[-1].get("content") if msgs else None
        parts = content if isinstance(content, list) else [{"type": "text", "text": content or ""}]
        for p in parts:
            if isinstance(p, dict) and p.get("type") == "text":
                name = BY_PROMPT.get((p.get("text") or "").strip())
                if name:
                    return name
    except (ValueError, AttributeError, TypeError, IndexError):
        pass
    return "page"


def _conn(name):
    cache = getattr(_LOCAL, "conns", None)
    if cache is None:
        cache = _LOCAL.conns = {}
    c = cache.get(name)
    if c is None:
        u = BACKENDS[name]
        c = cache[name] = http.client.HTTPConnection(u.hostname, u.port, timeout=3600)
    return c


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _forward(self, name, body):
        headers = {"Content-Type": self.headers.get("Content-Type", "application/json")}
        for attempt in (0, 1):   # reconnect once if the backend closed the keep-alive connection
            c = _conn(name)
            try:
                c.request(self.command, self.path, body=body, headers=headers)
                r = c.getresponse()
                return r.status, r.getheader("Content-Type", "application/json"), r.read()
            except (http.client.HTTPException, OSError):
                c.close()
                _LOCAL.conns.pop(name, None)
                if attempt:
                    raise
        raise RuntimeError("unreachable")

    def _handle(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        if self.command == "GET" and self.path == "/lg2/stats":
            with LOCK:
                data = json.dumps(dict(COUNTS)).encode()
            status, ctype = 200, "application/json"
        else:
            name = route(body) if (self.command == "POST" and body) else "page"
            with LOCK:
                COUNTS[f"{self.command} {name}"] += 1
            try:
                status, ctype, data = self._forward(name, body)
            except Exception as exc:   # noqa: BLE001 - report backend errors to the parsing API, which retries
                status, ctype, data = 502, "text/plain", f"lg2 router: {name} backend error: {exc}".encode()
                with LOCK:
                    COUNTS[f"error {name}"] += 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _handle


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", int(os.environ["LG2_PORT"])), Handler)
    srv.daemon_threads = True
    print(f"lg2 router on {srv.server_address}: " + ", ".join(f"{k}={v.geturl()}" for k, v in BACKENDS.items()), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
