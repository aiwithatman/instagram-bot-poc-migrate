"""Command server — remote control via HTTP from anywhere.
Usage:
    python scripts/cmd_server.py            # starts on port 9090
    python scripts/cmd_server.py --tunnel   # also creates public URL via serveo.net

Then from your phone: https://<url>/check  (or any endpoint below)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "anime123"  # simple auth — change if you want
HOST = "0.0.0.0"
PORT = 9090


def _run(script: str, *args: str) -> str:
    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    cmd = [python, str(ROOT / "scripts" / script), *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        out = r.stdout + r.stderr
        return out[-2000:] if len(out) > 2000 else out
    except Exception as e:
        return f"Error: {e}"


class Handler(BaseHTTPRequestHandler):
    def _auth(self) -> bool:
        q = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(q)
        tok = params.get("token", [""])[0]
        if tok != TOKEN and self.headers.get("X-Token") != TOKEN:
            self._send(401, {"error": "Add ?token=anime123 or X-Token header"})
            return False
        return True

    def _send(self, status: int, data: dict):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2).encode())

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if not self._auth():
            return

        if path == "/check":
            out = _run("check_best_reel.py")
            self._send(200, {"ok": True, "output": out})

        elif path == "/status":
            r = subprocess.run(["schtasks", "/query", "/fo", "csv"], capture_output=True, text=True)
            tasks = [l for l in r.stdout.splitlines() if "AnimeNews" in l or "InstagramBot" in l]
            self._send(200, {"tasks": tasks[:20]})

        elif path == "/sasakibe":
            out = _run("publish_scene_reel.py", "sasakibe_bankai", "--hook", "A Bankai Even Yamamoto Feared", "--skip-verification")
            self._send(200, {"ok": True, "output": out})

        elif path == "/batch":
            out = _run("run_daily_batch.py", "evening", "--dry-run")
            self._send(200, {"ok": True, "output": out})

        elif path == "/plan":
            try:
                plan = json.loads((ROOT / "output" / "daily_plan.json").read_text())
                self._send(200, {"ok": True, "plan": plan})
            except Exception as e:
                self._send(500, {"error": str(e)})

        elif path == "/recent":
            try:
                log = []
                p = ROOT / "data" / "post_history.jsonl"
                if p.exists():
                    for line in p.read_text().splitlines()[-10:]:
                        if line.strip():
                            log.append(json.loads(line))
                self._send(200, {"ok": True, "recent": log})
            except Exception as e:
                self._send(500, {"error": str(e)})

        else:
            self._send(404, {"error": "Unknown endpoint", "endpoints": ["/check","/status","/sasakibe","/batch","/plan","/recent"]})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if not self._auth():
            return
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode() if content_len else "{}"
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            data = {}

        if path == "/publish":
            slug = data.get("slug", "")
            hook = data.get("hook", "")
            args = [slug]
            if hook:
                args += ["--hook", hook]
            args.append("--skip-verification")
            out = _run("publish_scene_reel.py", *args)
            self._send(200, {"ok": True, "output": out})
        else:
            self._send(404, {"error": f"Unknown POST endpoint: {path}"})

    def log_message(self, fmt, *args):
        print(f"[CMD] {args[0]} {args[1]}", flush=True)


def main():
    print(f"[CMD] Server on http://{HOST}:{PORT}/")
    print(f"[CMD] Token: {TOKEN}")
    print(f"[CMD] Endpoints: /check /status /sasakibe /batch /plan /recent /publish")
    if "--tunnel" in sys.argv:
        import threading
        def _tunnel():
            ssh = subprocess.Popen(
                ["ssh", "-o", "StrictHostKeyChecking=no", "-R", "80:localhost:9090", "serveo.net"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            for line in ssh.stdout:
                print(f"[TUNNEL] {line.strip()}")
                if "forwarding" in line.lower() or "http" in line.lower():
                    print(f"\n{'='*60}")
                    print(f"  PHONE URL: {line.strip()}")
                    print(f"{'='*60}\n")
        threading.Thread(target=_tunnel, daemon=True).start()
    HTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
