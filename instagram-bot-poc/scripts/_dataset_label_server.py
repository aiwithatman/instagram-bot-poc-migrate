"""Interactive labeling server — run this, then open the review page.
Click 'Good' or 'Bad' to move frames between classes immediately."""
import json, os
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse

BASE = Path(__file__).resolve().parent.parent / "data" / "vision_dataset" / "labeled"
GOOD_DIR = BASE / "good"
BAD_DIR = BASE / "bad"
PORT = 8766

# Collect ALL frame info once
all_frames = []
for f in sorted(GOOD_DIR.iterdir()):
    all_frames.append({"name": f.name, "label": "good"})
for f in sorted(BAD_DIR.iterdir()):
    all_frames.append({"name": f.name, "label": "bad"})

class LabelHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/frames":
            self.send_json(all_frames)
        elif parsed.path == "/api/stats":
            self.send_json({"good": len(list(GOOD_DIR.iterdir())),
                            "bad": len(list(BAD_DIR.iterdir()))})
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/relabel":
            length = int(self.headers["Content-Length"])
            body = self.rfile.read(length)
            data = json.loads(body)
            fname = data["name"]
            new_label = data["label"]
            # Move file
            src = GOOD_DIR / fname
            if not src.exists():
                src = BAD_DIR / fname
            dst = GOOD_DIR / fname if new_label == "good" else BAD_DIR / fname
            if src.exists() and src != dst:
                src.rename(dst)
            self.send_json({"ok": True, "stats": {
                "good": len(list(GOOD_DIR.iterdir())),
                "bad": len(list(BAD_DIR.iterdir()))
            }})
        else:
            self.send_error(404)

    def send_json(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

if __name__ == "__main__":
    os.chdir(str(BASE))
    server = HTTPServer(("0.0.0.0", PORT), LabelHandler)
    print(f"Labeling server at http://localhost:{PORT}")
    print(f"Open this in Chrome alongside review.html to fix labels")
    server.serve_forever()
