"""LAN file server + FTP zone — for sending videos from phone to bot.

Run:
    python scripts/serve_output.py [port] [ftp_port]

HTTP (upload form + file listing):
    http://192.168.0.107:8765

FTP (phone file manager — CX File Explorer, etc):
    ftp://192.168.0.107:2121
    user: bot    pass: bot

QR code saved as qr_output.png (links to the HTTP upload page).
"""

import argparse
import ftplib
import http.server
import io
import json
import os
import socket
import sys
import threading
import uuid
from pathlib import Path
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer

HERE = Path(__file__).resolve().parent.parent  # project root
OUTPUT_DIR = HERE / "output"
PENDING_DIR = HERE / "pending"
PASTE_DIR = HERE / "pastes"
QR_PATH = HERE / "qr_output.png"

FTP_USER = "bot"
FTP_PASS = "bot"

UPLOAD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<title>Bot Upload</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,sans-serif;background:#0d1117;color:#c9d1d9;min-height:100vh;padding:20px}}
h1{{font-size:22px;margin-bottom:5px}}
p{{color:#8b949e;font-size:14px;margin-bottom:20px}}
.container{{max-width:500px;margin:0 auto}}
.section{{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px;margin:15px 0}}
.btn{{display:inline-block;background:#238636;color:#fff;padding:14px 28px;border-radius:8px;font-size:18px;cursor:pointer;border:none;width:100%;text-align:center;margin:10px 0}}
.btn:hover{{background:#2ea043}}
.btn.orange{{background:#d29922}}
.btn.orange:hover{{background:#e3b341}}
input[type=file]{{display:none}}
#filename{{margin:10px 0;font-size:14px;color:#8b949e}}
input,textarea{{width:100%;padding:12px;border:1px solid #30363d;border-radius:6px;background:#161b22;color:#c9d1d9;font-size:16px;margin:10px 0;resize:vertical;font-family:inherit}}
.status{{padding:12px;border-radius:6px;margin:10px 0;display:none}}
.status.ok{{display:block;background:#23863633;border:1px solid #238636}}
.status.err{{display:block;background:#da363333;border:1px solid #da3633}}
.files{{margin-top:10px}}
.files a{{color:#58a6ff;display:inline-block;padding:4px 8px;font-size:13px}}
.files a:hover{{text-decoration:underline}}
.ftp-info{{font-size:13px;line-height:1.6}}
.ftp-info code{{color:#f0883e}}
</style>
</head>
<body>
<div class=container>
<h1>Bot Server</h1>
<p>Upload videos, images & share text</p>

<div class=section>
<h2>Upload file</h2>
<form id=form enctype=multipart/form-data>
<input type=file name=video id=video accept="video/*,image/*" required>
<label for=video class=btn>Choose Video</label>
<p id=filename></p>
<input type=text id=caption name=caption placeholder="Spoken text (for subtitles)">
<button type=submit class=btn>Upload</button>
</form>
<div id=status class=status></div>
<div class=ftp-info>
<b>FTP Zone</b><br>
Host: <code>{ftp_host}</code><br>
Port: <code>{ftp_port}</code><br>
User: <code>{ftp_user}</code> / Pass: <code>{ftp_pass}</code><br>
Open in your phone's file manager to browse files directly.
</div>
</div>

<div class=section>
<h2>Pastebin</h2>
<p style=font-size:13px;margin-bottom:5px>Share text snippets (max 100 KB)</p>
<textarea id=paste-text rows=6 placeholder="Paste or type text here..."></textarea>
<button class="btn orange" onclick=createPaste()>Create Paste</button>
<div id=paste-result class=status></div>
<div id=paste-list class=files></div>
</div>

<div class=section>
<h2>Recent files</h2>
<div class=files>{files_html}</div>
</div>
</div>
<script>
document.getElementById('video').onchange=function(){{document.getElementById('filename').textContent=this.files[0].name}};
document.getElementById('form').onsubmit=async function(e){{e.preventDefault();
var fd=new FormData(this),s=document.getElementById('status');
s.className='status';s.textContent='Uploading...';
var r=await fetch('/upload',{{method:'POST',body:fd}});
var j=await r.json();
s.className='status '+(j.ok?'ok':'err');
s.textContent=j.ok?'Uploaded: '+j.filename:(j.error||'Failed');
}};
async function createPaste(){{var t=document.getElementById('paste-text'),r=document.getElementById('paste-result');
r.className='status';r.textContent='Creating...';
var j=await(await fetch('/paste',{{method:'POST',body:t.value}})).json();
r.className='status '+(j.ok?'ok':'err');
if(j.ok){{var u=location.origin+'/paste/'+j.id;r.innerHTML='Created! <a href=\"'+u+'\">'+u+'</a>';loadPastes()}}else{{r.textContent=j.error||'Failed'}}}}
async function loadPastes(){{var d=document.getElementById('paste-list');
var j=await(await fetch('/pastes')).json();
d.innerHTML=j.pastes.map(function(p){{return '<a href=\"/paste/'+p.id+'\">'+p.id+' ('+p.size+')</a>'}}).join('')}}
loadPastes();
</script>
</body>
</html>"""


class UploadHandler(http.server.SimpleHTTPRequestHandler):
    """Serves files from OUTPUT_DIR, handles /upload POST."""

    def _send_json(self, data: dict, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _render_html(self) -> bytes:
        files_html = ""
        if OUTPUT_DIR.is_dir():
            for f in sorted(OUTPUT_DIR.iterdir())[-30:]:
                if f.is_file() and not f.name.startswith("."):
                    size = f.stat().st_size // 1024
                    if size > 1024:
                        size = f"{size // 1024} MB"
                    else:
                        size = f"{size} KB"
                    files_html += f'<a href="/{f.name}">{f.name} ({size})</a>'
        return UPLOAD_HTML.format(
            files_html=files_html,
            ftp_host=ftp_host,
            ftp_port=ftp_port,
            ftp_user=FTP_USER,
            ftp_pass=FTP_PASS,
        ).encode("utf-8")

    def _serve_text(self, text: str, status=200):
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/upload"):
            self.send_response(200)
            body = self._render_html()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith("/paste/"):
            pid = self.path.split("/paste/", 1)[-1].strip("/")
            paste_file = PASTE_DIR / f"{pid}.txt"
            if not paste_file.exists():
                self._send_json({"ok": False, "error": "Paste not found"}, 404)
                return
            text = paste_file.read_text(encoding="utf-8")
            self._serve_text(text)
            return

        if self.path == "/pastes":
            pastes = []
            if PASTE_DIR.is_dir():
                for f in sorted(PASTE_DIR.iterdir(), reverse=True)[:20]:
                    size = f.stat().st_size
                    pastes.append({"id": f.stem, "size": f"{size} B" if size < 1024 else f"{size//1024} KB"})
            self._send_json({"pastes": pastes})
            return

        return super().do_GET()

    def do_POST(self):
        if self.path == "/paste":
            content_len = int(self.headers.get("Content-Length", 0))
            if content_len > 100 * 1024:
                self._send_json({"ok": False, "error": "Paste too large (max 100 KB)"}, 413)
                return
            body = self.rfile.read(content_len).decode("utf-8", errors="replace")
            pid = uuid.uuid4().hex[:12]
            PASTE_DIR.mkdir(parents=True, exist_ok=True)
            (PASTE_DIR / f"{pid}.txt").write_text(body, encoding="utf-8")
            print(f"[HTTP] Paste created: {pid} ({len(body)} B)")
            self._send_json({"ok": True, "id": pid})
            return

        if self.path != "/upload":
            self._send_json({"ok": False, "error": "Not found"}, 404)
            return

        content_len = int(self.headers.get("Content-Length", 0))
        if content_len > 500 * 1024 * 1024:
            self._send_json({"ok": False, "error": "File too large (max 500 MB)"}, 413)
            return

        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._send_json({"ok": False, "error": "Expected multipart/form-data"}, 400)
            return

        boundary = content_type.split("boundary=", 1)[-1].strip()
        body = self.rfile.read(content_len)

        PENDING_DIR.mkdir(parents=True, exist_ok=True)

        video_data = None
        caption = ""
        filename = f"phone_{uuid.uuid4().hex[:8]}.mp4"

        for part in body.split(b"--" + boundary.encode()):
            if b'name="video"' in part:
                for line in part.split(b"\r\n"):
                    if line.startswith(b"Content-Disposition"):
                        if b'filename="' in line:
                            orig = line.split(b'filename="')[1].split(b'"')[0].decode()
                            if orig:
                                ext = orig.rsplit(".", 1)[-1] if "." in orig else "mp4"
                                filename = f"phone_{uuid.uuid4().hex[:8]}.{ext}"
                idx = part.find(b"\r\n\r\n")
                if idx > 0:
                    video_data = part[idx + 4:].rstrip(b"\r\n- ")
            elif b'name="caption"' in part:
                idx = part.find(b"\r\n\r\n")
                if idx > 0:
                    caption = part[idx + 4:].rstrip(b"\r\n- ").decode("utf-8", errors="replace")

        if not video_data or len(video_data) < 256:
            self._send_json({"ok": False, "error": "No valid file received"}, 400)
            return

        dest = PENDING_DIR / filename
        dest.write_bytes(video_data)
        print(f"[HTTP] Uploaded: {filename} ({len(video_data) // 1024} KB)")

        if caption:
            cap_path = PENDING_DIR / f"{dest.stem}.txt"
            cap_path.write_text(caption, encoding="utf-8")
            print(f"[HTTP] Caption: {cap_path.name}")

        self._send_json({"ok": True, "filename": filename})

    def log_message(self, fmt, *args):
        if any(x in str(args) for x in ("404", "upload")):
            super().log_message(fmt, *args)

    def guess_type(self, path):
        base, ext = os.path.splitext(path)
        if ext.lower() == ".mp4":
            return "video/mp4"
        return super().guess_type(path)


def _local_ip() -> str:
    for family in (socket.AF_INET,):
        for kind in (socket.SOCK_DGRAM, socket.SOCK_STREAM):
            try:
                s = socket.socket(family, kind)
                s.settimeout(0.1)
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
                s.close()
                if ip and not ip.startswith("127."):
                    return ip
            except Exception:
                pass
    return "127.0.0.1"


def _generate_qr(url: str) -> Path:
    import qrcode
    qr = qrcode.make(url)
    qr.save(QR_PATH)
    return QR_PATH


def _run_ftp(port: int, host: str):
    """Start FTP server in a background thread."""
    authorizer = DummyAuthorizer()
    # Pending — read + write (upload, delete, list)
    authorizer.add_user(FTP_USER, FTP_PASS, str(PENDING_DIR), perm="elradfmw")
    # Output — read-only
    authorizer.add_user("viewer", FTP_PASS, str(OUTPUT_DIR), perm="elr")
    authorizer.add_anonymous(str(OUTPUT_DIR), perm="elr")

    handler = FTPHandler
    handler.authorizer = authorizer
    handler.banner = "Bot FTP Zone — upload to pending/, browse output/"

    server = FTPServer((host, port), handler)
    print(f"[FTP]  ftp://{host}:{port}  (user={FTP_USER} pass={FTP_PASS})")
    server.serve_forever()


# Globals set from main()
ftp_host = "0.0.0.0"
ftp_port = 2121


def main():
    global ftp_host, ftp_port

    ap = argparse.ArgumentParser(description="Upload server + FTP zone")
    ap.add_argument("port", nargs="?", type=int, default=8765, help="HTTP port (default 8765)")
    ap.add_argument("ftp_port", nargs="?", type=int, default=2121, help="FTP port (default 2121)")
    ap.add_argument("--no-qr", action="store_true", help="Skip QR generation")
    args = ap.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_DIR.mkdir(parents=True, exist_ok=True)

    ip = _local_ip()
    http_url = f"http://{ip}:{args.port}"
    ftp_host = ip
    ftp_port = args.ftp_port

    if not args.no_qr:
        qr_png = _generate_qr(http_url)
        print("=" * 54)
        print(f"  HTTP Upload:  {http_url}")
        print(f"  FTP Zone:     ftp://{ip}:{args.ftp_port}")
        print(f"  FTP login:    {FTP_USER} / {FTP_PASS}")
        print(f"  QR code:      {qr_png}")
        print("=" * 54)
        qr_path = HERE / "qr_output.png"

    # Start FTP in background
    ftpd = threading.Thread(target=_run_ftp, args=(args.ftp_port, "0.0.0.0"), daemon=True)
    ftpd.start()

    # Start HTTP
    os.chdir(str(OUTPUT_DIR))
    server = http.server.HTTPServer(("0.0.0.0", args.port), UploadHandler)
    print(f"[HTTP] {http_url}  (Ctrl+C to stop)")
    print(f"       Open in phone browser to upload videos")
    print(f"       Or use any FTP client to browse files")
    print(f"       Then: python scripts/publish_phone_video.py")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[+] Stopped.")


if __name__ == "__main__":
    main()
