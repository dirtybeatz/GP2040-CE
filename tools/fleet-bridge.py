#!/usr/bin/env python3
"""
tools/fleet-bridge.py - Lokale Live-Bridge (CORS-Proxy + Static Server) fuer den GP2040-CE Fleet-Manager.
Keine externen Pakete noetig (reine Python-3-Standardbibliothek).

Standard:
  - Hoert auf http://127.0.0.1:8765
  - Liefert den Ordner tools/ direkt ueber HTTP aus (z. B. /index.html)
  - GET  /bridge/status          -> Prueft Erreichbarkeit des Controllers (192.168.7.1)
  - ANY  /bridge/api/<endpunkt>  -> Leitet 1:1 an http://<target>/api/<endpunkt> weiter (inkl. CORS)
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


class FleetBridgeHandler(SimpleHTTPRequestHandler):
    target_base: str = "http://192.168.7.1"
    timeout_sec: float = 3.0

    def __init__(self, *args, directory: str | None = None, **kwargs):
        super().__init__(*args, directory=directory, **kwargs)

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, X-Requested-With")
        self.send_header("Cache-Control", "no-store")

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _probe_controller(self) -> tuple[bool, str]:
        probe_url = f"{self.target_base.rstrip('/')}/api/getUsedPins"
        req = urllib.request.Request(probe_url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=min(self.timeout_sec, 1.5)) as resp:
                return (200 <= resp.status < 400), f"HTTP {resp.status}"
        except urllib.error.HTTPError as exc:
            return (exc.code < 500), f"HTTP {exc.code}"
        except Exception as exc:
            return False, str(exc)

    def _proxy_to_controller(self, method: str) -> None:
        parsed = urlsplit(self.path)
        api_subpath = parsed.path[len("/bridge/api/"):]
        target_url = f"{self.target_base.rstrip('/')}/api/{api_subpath}"
        if parsed.query:
            target_url = f"{target_url}?{parsed.query}"

        content_len = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(content_len) if content_len > 0 else None

        headers = {"Accept": self.headers.get("Accept", "application/json, */*")}
        content_type = self.headers.get("Content-Type")
        if content_type:
            headers["Content-Type"] = content_type

        req = urllib.request.Request(target_url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                resp_data = resp.read()
                self.send_response(resp.status)
                self._send_cors_headers()
                self.send_header(
                    "Content-Type",
                    resp.headers.get("Content-Type", "application/json; charset=utf-8"),
                )
                self.send_header("Content-Length", str(len(resp_data)))
                self.end_headers()
                self.wfile.write(resp_data)
        except urllib.error.HTTPError as exc:
            err_data = exc.read()
            self.send_response(exc.code)
            self._send_cors_headers()
            self.send_header(
                "Content-Type",
                exc.headers.get("Content-Type", "application/json; charset=utf-8"),
            )
            self.send_header("Content-Length", str(len(err_data)))
            self.end_headers()
            self.wfile.write(err_data)
        except Exception as exc:
            self._send_json(
                502,
                {
                    "ok": False,
                    "error": "Controller unter Ziel-IP nicht erreichbar (WebConfig-Modus aktiv?)",
                    "target": target_url,
                    "detail": str(exc),
                },
            )

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        path_only = urlsplit(self.path).path
        if path_only == "/bridge/status":
            reachable, detail = self._probe_controller()
            self._send_json(
                200,
                {
                    "ok": True,
                    "bridge": True,
                    "controllerReachable": reachable,
                    "target": self.target_base,
                    "detail": detail,
                },
            )
            return
        if path_only.startswith("/bridge/api/"):
            self._proxy_to_controller("GET")
            return
        super().do_GET()

    def do_POST(self) -> None:
        if urlsplit(self.path).path.startswith("/bridge/api/"):
            self._proxy_to_controller("POST")
            return
        self._send_json(404, {"ok": False, "error": "Unbekannter POST-Endpunkt"})

    def do_PUT(self) -> None:
        if urlsplit(self.path).path.startswith("/bridge/api/"):
            self._proxy_to_controller("PUT")
            return
        self._send_json(404, {"ok": False, "error": "Unbekannter PUT-Endpunkt"})

    def do_DELETE(self) -> None:
        if urlsplit(self.path).path.startswith("/bridge/api/"):
            self._proxy_to_controller("DELETE")
            return
        self._send_json(404, {"ok": False, "error": "Unbekannter DELETE-Endpunkt"})


def main() -> int:
    parser = argparse.ArgumentParser(description="GP2040-CE Fleet-Manager lokale Live-Bridge")
    parser.add_argument("--host", default="127.0.0.1", help="Bind-Adresse (Standard: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port (Standard: 8765)")
    parser.add_argument("--target", default="http://192.168.7.1", help="Controller-URL (Standard: http://192.168.7.1)")
    parser.add_argument("--dir", default=None, help="Statischer Ordner (Standard: Ordner dieses Skripts)")
    parser.add_argument("--timeout", type=float, default=3.0, help="HTTP-Timeout in Sekunden (Standard: 3.0)")
    args = parser.parse_args()

    serve_dir = Path(args.dir).resolve() if args.dir else Path(__file__).resolve().parent
    if not serve_dir.is_dir():
        print(f"[FEHLER] Verzeichnis nicht gefunden: {serve_dir}", file=sys.stderr)
        return 1

    class ConfiguredHandler(FleetBridgeHandler):
        target_base = args.target.rstrip("/")
        timeout_sec = args.timeout

        def __init__(self, *h_args, **h_kwargs):
            super().__init__(*h_args, directory=str(serve_dir), **h_kwargs)

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((args.host, args.port), ConfiguredHandler)
    print("=== GP2040-CE Fleet-Manager Live-Bridge ===")
    print(f"Dashboard : http://{args.host}:{args.port}/index.html")
    print(f"Status    : http://{args.host}:{args.port}/bridge/status")
    print(f"Proxy     : http://{args.host}:{args.port}/bridge/api/<endpoint> -> {args.target.rstrip('/')}/api/<endpoint>")
    print("Beenden mit Strg+C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBridge gestoppt.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
