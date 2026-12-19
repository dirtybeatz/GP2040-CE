#!/usr/bin/env python3
"""
tools/fleet-bridge.py - Lokale Live-Bridge (CORS-Proxy, JSON-Backups & Auto-Flasher)
fuer den GP2040-CE Fleet-Manager.
Keine externen Pakete noetig (reine Python-3-Standardbibliothek).

Endpunkte (Standard: http://127.0.0.1:8765):
  - GET  /bridge/status              -> Bridge-Status, Controller-Erreichbarkeit, Backup-/Flash-Infos
  - ANY  /bridge/api/<endpunkt>      -> 1:1 CORS-Proxy an http://<target>/api/<endpunkt>
  - GET  /bridge/backups             -> Listet gespeicherte JSON-Backups aus backups/
  - GET  /bridge/backups/<datei>     -> Laedt eine gespeicherte Backup-JSON-Datei
  - POST /bridge/backup              -> Speichert uebergebenes JSON oder zieht ein Live-Backup von 192.168.7.1
  - POST /bridge/flash               -> Startet auto-flash.ps1 mit sicheren, geprueften Parametern
  - GET  /bridge/flash/status        -> Liefert Status & Live-Logs des laufenden/letzten Flash-Jobs
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")
SAFE_BOARD_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")

LIVE_BACKUP_ENDPOINTS = (
    ("gamepadOptions", "/api/getGamepadOptions"),
    ("pinMappings", "/api/getPinMappings"),
    ("macroAddonOptions", "/api/getMacroAddonOptions"),
    ("addonOptions", "/api/getAddonOptions"),
    ("displayOptions", "/api/getDisplayOptions"),
    ("ledOptions", "/api/getLedOptions"),
)


def utc_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def timestamp_slug() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def sanitize_slug(raw: str, fallback: str = "controller") -> str:
    cleaned = SAFE_NAME_RE.sub("-", (raw or "").strip()).strip("-.")
    return cleaned[:48] or fallback


def resolve_inside(base_dir: Path, filename: str) -> Path | None:
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    candidate = (base_dir / filename).resolve()
    try:
        candidate.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return candidate


def detect_repo_root(script_path: Path) -> Path:
    parent = script_path.resolve().parent
    if parent.name.lower() == "tools":
        return parent.parent
    return parent


def find_flash_script(repo_root: Path, explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        return p if p.is_file() else None
    candidates = (
        repo_root / "tools" / "auto-flash.ps1",
        repo_root / "auto-flash.ps1",
    )
    for c in candidates:
        if c.is_file():
            return c.resolve()
    return None


def find_powershell_exe() -> str | None:
    for exe in ("pwsh", "powershell.exe", "powershell"):
        found = shutil.which(exe)
        if found:
            return found
    return None


class FlashJobManager:
    """Verwaltet genau einen laufenden auto-flash.ps1-Prozess inkl. Log-Ringpuffer."""

    def __init__(self, max_log_lines: int = 300) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._pid: int | None = None
        self._exit_code: int | None = None
        self._started_at: str | None = None
        self._finished_at: str | None = None
        self._command: list[str] = []
        self._detached = False
        self._error: str | None = None
        self._logs: collections.deque[str] = collections.deque(maxlen=max_log_lines)

    def _snapshot_unlocked(self) -> dict:
        return {
            "running": self._running,
            "pid": self._pid,
            "exitCode": self._exit_code,
            "startedAt": self._started_at,
            "finishedAt": self._finished_at,
            "detachedWindow": self._detached,
            "command": list(self._command),
            "error": self._error,
            "logs": list(self._logs),
        }

    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot_unlocked()

    def start(self, cmd: list[str], cwd: Path, detached_window: bool = False) -> tuple[bool, str, dict]:
        with self._lock:
            if self._running:
                return False, "Es laeuft bereits ein auto-flash.ps1-Vorgang.", self._snapshot_unlocked()

            self._running = True
            self._pid = None
            self._exit_code = None
            self._started_at = utc_iso()
            self._finished_at = None
            self._command = list(cmd)
            self._detached = detached_window
            self._error = None
            self._logs.clear()

        if detached_window and os.name == "nt":
            try:
                creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
                proc = subprocess.Popen(cmd, cwd=str(cwd), creationflags=creation_flags)
            except Exception as exc:
                with self._lock:
                    self._running = False
                    self._error = str(exc)
                    self._finished_at = utc_iso()
                    snap = self._snapshot_unlocked()
                return False, f"Konnte PowerShell-Fenster nicht starten: {exc}", snap

            with self._lock:
                self._pid = proc.pid
                self._logs.append(f"[{utc_iso()}] Gestartet im separaten PowerShell-Fenster (PID {proc.pid}).")
                snap = self._snapshot_unlocked()

            threading.Thread(target=self._wait_detached, args=(proc,), daemon=True).start()
            return True, "auto-flash.ps1 im neuen PowerShell-Fenster gestartet.", snap

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:
            with self._lock:
                self._running = False
                self._error = str(exc)
                self._finished_at = utc_iso()
                snap = self._snapshot_unlocked()
            return False, f"Konnte auto-flash.ps1 nicht starten: {exc}", snap

        with self._lock:
            self._pid = proc.pid
            self._logs.append(f"[{utc_iso()}] Prozess gestartet (PID {proc.pid}).")
            snap = self._snapshot_unlocked()

        threading.Thread(target=self._pump_output, args=(proc,), daemon=True).start()
        return True, "auto-flash.ps1 gestartet.", snap

    def _wait_detached(self, proc: subprocess.Popen) -> None:
        code = proc.wait()
        with self._lock:
            self._exit_code = code
            self._finished_at = utc_iso()
            self._running = False
            self._logs.append(f"[{self._finished_at}] Prozess beendet (Exit-Code {code}).")

    def _pump_output(self, proc: subprocess.Popen) -> None:
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                cleaned = line.rstrip("\r\n")
                with self._lock:
                    self._logs.append(cleaned)
        finally:
            code = proc.wait()
            with self._lock:
                self._exit_code = code
                self._finished_at = utc_iso()
                self._running = False
                self._logs.append(f"[{self._finished_at}] Prozess beendet (Exit-Code {code}).")


class FleetBridgeHandler(SimpleHTTPRequestHandler):
    target_base: str = "http://192.168.7.1"
    timeout_sec: float = 3.0
    repo_root: Path = Path(".")
    backup_dir: Path = Path("backups")
    flash_script: Path | None = None
    flash_manager: FlashJobManager = FlashJobManager()

    def __init__(self, *args, directory: str | None = None, **kwargs):
        super().__init__(*args, directory=directory, **kwargs)

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, X-Requested-With")
        self.send_header("Cache-Control", "no-store")

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self, max_bytes: int = 8 * 1024 * 1024) -> tuple[dict | list | None, str | None]:
        raw_len = self.headers.get("Content-Length", "0") or "0"
        try:
            content_len = int(raw_len)
        except ValueError:
            return None, "Ungueltiger Content-Length-Header"
        if content_len < 0 or content_len > max_bytes:
            return None, f"Payload zu gross (max. {max_bytes} Bytes)"
        if content_len == 0:
            return {}, None
        raw = self.rfile.read(content_len)
        try:
            return json.loads(raw.decode("utf-8")), None
        except Exception as exc:
            return None, f"Ungueltiges JSON im Request-Body: {exc}"

    def _fetch_controller_json(self, api_path: str, timeout: float | None = None) -> tuple[bool, object]:
        url = f"{self.target_base.rstrip('/')}{api_path}"
        req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout_sec) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return True, json.loads(raw)
        except Exception as exc:
            return False, str(exc)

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

    def _handle_list_backups(self) -> None:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        entries = []
        for p in sorted(self.backup_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            st = p.stat()
            entries.append(
                {
                    "filename": p.name,
                    "sizeBytes": st.st_size,
                    "modifiedAt": dt.datetime.fromtimestamp(st.st_mtime, tz=dt.timezone.utc).strftime(
                        "%Y-%m-%dT%H:%M:%SZ"
                    ),
                }
            )
        self._send_json(
            200,
            {
                "ok": True,
                "backupDir": str(self.backup_dir),
                "count": len(entries),
                "backups": entries,
            },
        )

    def _handle_get_backup(self, raw_name: str) -> None:
        filename = unquote(raw_name)
        target = resolve_inside(self.backup_dir, filename)
        if target is None or not target.name.lower().endswith(".json"):
            self._send_json(400, {"ok": False, "error": "Ungueltiger Backup-Dateiname."})
            return
        if not target.is_file():
            self._send_json(404, {"ok": False, "error": f"Backup nicht gefunden: {filename}"})
            return
        data = target.read_bytes()
        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle_save_backup(self) -> None:
        payload, err = self._read_json_body()
        if err:
            self._send_json(400, {"ok": False, "error": err})
            return

        self.backup_dir.mkdir(parents=True, exist_ok=True)

        board = "controller"
        explicit_filename = ""
        fetch_live = False
        data_to_save: object = payload

        if isinstance(payload, dict):
            board = sanitize_slug(str(payload.get("board") or payload.get("boardName") or "controller"))
            explicit_filename = str(payload.get("filename") or "").strip()
            fetch_live = bool(payload.get("fetchLive")) or str(payload.get("mode", "")).lower() == "live"
            if "data" in payload and not fetch_live:
                data_to_save = payload["data"]

        if fetch_live:
            sections: dict[str, object] = {}
            errors: dict[str, str] = {}
            for key, ep in LIVE_BACKUP_ENDPOINTS:
                ok, res = self._fetch_controller_json(ep)
                if ok:
                    sections[key] = res
                else:
                    errors[key] = str(res)
            if not sections:
                self._send_json(
                    502,
                    {
                        "ok": False,
                        "error": "Live-Backup fehlgeschlagen: kein Controller-Endpunkt erreichbar.",
                        "errors": errors,
                    },
                )
                return
            data_to_save = {
                "meta": {
                    "createdAt": utc_iso(),
                    "board": board,
                    "source": self.target_base,
                    "mode": "live",
                    "errors": errors,
                },
                "sections": sections,
            }

        if explicit_filename:
            safe_name = sanitize_slug(explicit_filename, fallback=f"{board}_{timestamp_slug()}")
            if not safe_name.lower().endswith(".json"):
                safe_name = f"{safe_name}.json"
        else:
            safe_name = f"{board}_{timestamp_slug()}.json"

        target = resolve_inside(self.backup_dir, safe_name)
        if target is None:
            self._send_json(400, {"ok": False, "error": "Ungueltiger Zielpfad fuer Backup."})
            return

        serialized = json.dumps(data_to_save, ensure_ascii=False, indent=2) + "\n"
        target.write_text(serialized, encoding="utf-8")

        self._send_json(
            200,
            {
                "ok": True,
                "filename": target.name,
                "path": str(target),
                "sizeBytes": len(serialized.encode("utf-8")),
                "mode": "live" if fetch_live else "payload",
            },
        )

    def _handle_start_flash(self) -> None:
        if self.flash_script is None or not self.flash_script.is_file():
            self._send_json(
                404,
                {
                    "ok": False,
                    "error": "auto-flash.ps1 wurde weder unter tools/auto-flash.ps1 noch im Repo-Root gefunden.",
                },
            )
            return

        ps_exe = find_powershell_exe()
        if not ps_exe:
            self._send_json(500, {"ok": False, "error": "Weder pwsh noch powershell.exe im PATH gefunden."})
            return

        payload, err = self._read_json_body()
        if err or not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": err or "JSON-Objekt als Request-Body erwartet."})
            return

        cmd = [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.flash_script)]

        board_filter = str(payload.get("boardFilter") or payload.get("board") or "").strip()
        if board_filter:
            if not SAFE_BOARD_RE.match(board_filter):
                self._send_json(400, {"ok": False, "error": "Ungueltiger boardFilter (nur A-Z, 0-9, ., _, -)."})
                return
            cmd.extend(["-BoardFilter", board_filter])

        local_uf2 = str(payload.get("localUf2") or "").strip()
        if local_uf2:
            uf2_path = Path(local_uf2).expanduser().resolve()
            if not uf2_path.is_file() or uf2_path.suffix.lower() != ".uf2":
                self._send_json(400, {"ok": False, "error": f"Ungueltige oder fehlende .uf2-Datei: {local_uf2}"})
                return
            cmd.extend(["-LocalUf2", str(uf2_path)])

        flash_nuke = str(payload.get("flashNukePath") or "").strip()
        if flash_nuke:
            nuke_path = Path(flash_nuke).expanduser().resolve()
            if not nuke_path.is_file() or nuke_path.suffix.lower() != ".uf2":
                self._send_json(400, {"ok": False, "error": f"Ungueltige flash_nuke .uf2-Datei: {flash_nuke}"})
                return
            cmd.extend(["-FlashNukePath", str(nuke_path)])

        if bool(payload.get("macrosOnly", False)):
            cmd.append("-MacrosOnly")

        detached_window = bool(payload.get("detachedWindow", False))
        started, message, snap = self.flash_manager.start(cmd, cwd=self.repo_root, detached_window=detached_window)
        status_code = 202 if started else (409 if snap.get("running") else 500)
        self._send_json(status_code, {"ok": started, "message": message, "job": snap})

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
                    "backupDir": str(self.backup_dir),
                    "flashScriptAvailable": bool(self.flash_script and self.flash_script.is_file()),
                    "flashScriptPath": str(self.flash_script) if self.flash_script else None,
                    "flashRunning": self.flash_manager.snapshot()["running"],
                },
            )
            return
        if path_only == "/bridge/backups":
            self._handle_list_backups()
            return
        if path_only.startswith("/bridge/backups/"):
            self._handle_get_backup(path_only[len("/bridge/backups/"):])
            return
        if path_only == "/bridge/flash/status":
            self._send_json(200, {"ok": True, "job": self.flash_manager.snapshot()})
            return
        if path_only.startswith("/bridge/api/"):
            self._proxy_to_controller("GET")
            return
        super().do_GET()

    def do_POST(self) -> None:
        path_only = urlsplit(self.path).path
        if path_only == "/bridge/backup":
            self._handle_save_backup()
            return
        if path_only == "/bridge/flash":
            self._handle_start_flash()
            return
        if path_only.startswith("/bridge/api/"):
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
    script_path = Path(__file__).resolve()
    resolved_root = detect_repo_root(script_path)

    parser = argparse.ArgumentParser(description="GP2040-CE Fleet-Manager lokale Live-Bridge")
    parser.add_argument("--host", default="127.0.0.1", help="Bind-Adresse (Standard: 127.0.0.1 - lokal lassen!)")
    parser.add_argument("--port", type=int, default=8765, help="Port (Standard: 8765)")
    parser.add_argument("--target", default="http://192.168.7.1", help="Controller-URL (Standard: http://192.168.7.1)")
    parser.add_argument("--dir", default=None, help="Statischer Ordner (Standard: Ordner dieses Skripts)")
    parser.add_argument("--backup-dir", default=None, help="Ordner fuer JSON-Backups (Standard: <repo>/backups)")
    parser.add_argument("--flash-script", default=None, help="Pfad zu auto-flash.ps1 (Standard: auto-erkannt)")
    parser.add_argument("--timeout", type=float, default=3.0, help="HTTP-Timeout in Sekunden (Standard: 3.0)")
    args = parser.parse_args()

    serve_dir = Path(args.dir).resolve() if args.dir else script_path.parent
    if not serve_dir.is_dir():
        print(f"[FEHLER] Verzeichnis nicht gefunden: {serve_dir}", file=sys.stderr)
        return 1

    resolved_backup_dir = (
        Path(args.backup_dir).resolve() if args.backup_dir else (resolved_root / "backups").resolve()
    )
    resolved_backup_dir.mkdir(parents=True, exist_ok=True)
    resolved_flash_script = find_flash_script(resolved_root, args.flash_script)
    job_manager = FlashJobManager()

    class ConfiguredHandler(FleetBridgeHandler):
        target_base = args.target.rstrip("/")
        timeout_sec = args.timeout
        repo_root = resolved_root
        backup_dir = resolved_backup_dir
        flash_script = resolved_flash_script
        flash_manager = job_manager

        def __init__(self, *h_args, **h_kwargs):
            super().__init__(*h_args, directory=str(serve_dir), **h_kwargs)

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((args.host, args.port), ConfiguredHandler)
    print("=== GP2040-CE Fleet-Manager Live-Bridge ===")
    print(f"Dashboard : http://{args.host}:{args.port}/index.html")
    print(f"Status    : http://{args.host}:{args.port}/bridge/status")
    print(f"Proxy     : http://{args.host}:{args.port}/bridge/api/<endpoint> -> {args.target.rstrip('/')}/api/<endpoint>")
    print(f"Backups   : {resolved_backup_dir} (GET /bridge/backups, POST /bridge/backup)")
    print(f"AutoFlash : {resolved_flash_script if resolved_flash_script else 'nicht gefunden'} (POST /bridge/flash)")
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
