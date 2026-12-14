#!/usr/bin/env python3
"""
Lokale CORS- & lwIP-Bridge für den GP2040-CE Fleet-Manager.
Start: python tools/fleet-bridge.py
"""
from __future__ import annotations

import argparse
import http.client
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import webbrowser

CONTROLLER_HOST = "192.168.7.1"
CONTROLLER_PORT = 80
TOOLS_DIR = Path(__file__).resolve().parent


def forward_to_controller(method: str, api_path: str, body: bytes | None = None) -> tuple[int, bytes, str]:
    conn = http.client.HTTPConnection(CONTROLLER_HOST, CONTROLLER_PORT, timeout=12)
    headers = {
        "Host": CONTROLLER_HOST,
        "Connection": "close",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
        headers["Content-Length"] = str(len(body))
    try:
        conn.request(method, f"/api/{api_path}", body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        ctype = resp.getheader("Content-Type", "application/json")
        return resp.status, data, ctype
    finally:
        conn.close()


class FleetBridgeHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(TOOLS_DIR), **kwargs)

    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/bridge/status":
            try:
                status, data, _ = forward_to_controller("GET", "getFirmwareVersion")
                fw = ""
                if status == 200:
                    try:
                        fw = json.loads(data.decode("utf-8")).get("version", "")
                    except Exception:
                        pass
                self._send_json(200, {"bridge": "ok", "controller_reachable": status == 200, "firmware": fw})
            except Exception:
                self._send_json(200, {"bridge": "ok", "controller_reachable": False, "firmware": ""})
            return

        if self.path.startswith("/bridge/api/"):
            api_ep = self.path.removeprefix("/bridge/api/").strip("/")
            try:
                status, data, ctype = forward_to_controller("GET", api_ep)
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as exc:
                self._send_json(502, {"error": str(exc)})
            return

        super().do_GET()

    def do_POST(self) -> None:
        if self.path.startswith("/bridge/api/"):
            api_ep = self.path.removeprefix("/bridge/api/").strip("/")
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                status, data, ctype = forward_to_controller("POST", api_ep, body=body)
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as exc:
                self._send_json(502, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Unknown POST route"})


def main() -> None:
    parser = argparse.ArgumentParser(description="GP2040-CE Fleet-Manager Bridge")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}/fleet-manager.html"
    print(f"[OK] Fleet-Manager erreichbar unter: {url}")
    if not args.no_browser:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", args.port), FleetBridgeHandler).serve_forever()


if __name__ == "__main__":
    main()
