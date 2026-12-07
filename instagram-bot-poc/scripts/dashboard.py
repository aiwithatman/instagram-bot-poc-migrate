"""Local web dashboard for AnimeNews bot — accessible from phone on same WiFi."""

from __future__ import annotations

import io
import json
import logging
import mimetypes
import sys
import os
import random
import socket
import subprocess
import time
import urllib.parse
from csv import reader as csv_reader
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

import src.content.anilist as anilist
from src.scene_pool import SCENES

HOST = "0.0.0.0"
PORT = 9090

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AnimeNews Bot Dashboard</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f0f23; color: #e0e0e0; padding: 16px; }
  h1 { color: #ff6b6b; font-size: 1.3em; margin-bottom: 12px; }
  h2 { color: #ffd93d; font-size: 1em; margin: 16px 0 8px; }
  .card { background: #1a1a3e; border-radius: 12px; padding: 14px; margin-bottom: 12px; }
  .stat { display: flex; justify-content: space-between; padding: 4px 0; font-size: 0.9em; }
  .stat .label { color: #888; }
  .stat .value { color: #fff; font-weight: 500; }
  .green { color: #51cf66; }
  .yellow { color: #ffd43b; }
  .red { color: #ff6b6b; }
  .blue { color: #74c0fc; }
  button { background: #ff6b6b; color: #fff; border: none; border-radius: 8px; padding: 10px 18px; font-size: 0.9em; cursor: pointer; margin: 4px; }
  button.sec { background: #364fc7; }
  button.green { background: #2f9e44; }
  button:active { opacity: 0.7; }
  .log { background: #0a0a1a; border-radius: 8px; padding: 10px; font-family: monospace; font-size: 0.8em; max-height: 200px; overflow-y: auto; white-space: pre-wrap; word-break: break-all; }
  .actions { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
  .toast { position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); background: #333; color: #fff; padding: 10px 20px; border-radius: 8px; font-size: 0.85em; display: none; z-index: 100; }
  .sched { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .sched-item { background: #14143a; border-radius: 6px; padding: 8px; text-align: center; font-size: 0.8em; }
  .sched-item .time { font-size: 1.1em; font-weight: 600; }
  .ip-note { text-align: center; color: #888; font-size: 0.8em; margin-top: 20px; }
  .custom-row { display: flex; flex-direction: column; gap: 6px; margin: 8px 0; }
  .custom-row input, .custom-row select { padding: 10px; border-radius: 8px; border: 1px solid #444; background: #14143a; color: #e0e0e0; font-size: 0.9em; }
  .custom-row .btn-row { display: flex; gap: 6px; align-items: center; }
  .custom-row .btn-row button { margin: 0; }
  .custom-row .btn-row input { flex: 1; }
  input::placeholder { color: #666; }
  select option { background: #1a1a3e; }
</style>
</head>
<body>
<h1>AnimeNews Bot</h1>
<div class="card">
  <h2>Schedule</h2>
  <div class="sched" id="schedule"></div>
</div>
<div class="card">
  <h2>Stats</h2>
  <div class="stat"><span class="label">Scene Pool</span><span class="value" id="sceneCount">---</span></div>
  <div class="stat"><span class="label">Total Published</span><span class="value" id="totalPublished">---</span></div>
  <div class="stat"><span class="label">Last Post</span><span class="value" id="lastPost">---</span></div>
  <div class="stat"><span class="label">Last Reel</span><span class="value" id="lastReel">---</span></div>
  <div class="stat"><span class="label">Token</span><span class="value" id="tokenStatus">---</span></div>
</div>
<div class="card">
  <h2>Quick Actions</h2>
  <div class="actions">
    <button onclick="runAction('post')">Random Post</button>
    <button class="sec" onclick="runAction('reel')">Random Reel</button>
    <button class="green" onclick="runAction('batch-morning')">Morning Batch</button>
    <button class="green" onclick="runAction('batch-late')">Late Batch</button>
    <button onclick="refresh()">Refresh</button>
  </div>
</div>
<div class="card">
  <h2>Custom Reel</h2>
  <div class="custom-row">
    <select id="reelSelector" onchange="document.getElementById('reelInput').value=this.value"></select>
    <div class="btn-row">
      <input id="reelInput" placeholder="Or type slug or anime name...">
      <button class="sec" onclick="customReel()">Post Reel</button>
    </div>
    <div class="btn-row">
      <input id="musicInput" placeholder="Background music (e.g. Bling-Bang-Bang-Born Creepy Nuts)">
      <button class="green" onclick="customReelWithMusic()">Post with Music</button>
    </div>
  </div>
</div>
<div class="card">
  <h2>Custom News Post</h2>
  <div class="custom-row">
    <div class="btn-row">
      <input id="postInput" placeholder="Anime name (e.g. One Piece)">
      <button onclick="customPost()">Fetch & Post</button>
    </div>
  </div>
</div>
<div class="card">
  <h2>Log</h2>
  <div class="log" id="log">Connecting to API...</div>
</div>
<div class="card" style="text-align:center">
  <h2>QR Code</h2>
  <img id="qrImg" src="" alt="QR" style="width:200px;height:200px;border-radius:8px;background:#fff;padding:8px;margin:8px auto;display:block">
</div>
<div class="ip-note" id="ipDisplay"></div>
<div class="toast" id="toast"></div>

<script>
async function fetchJSON(url, opts) {
  const r = await fetch(url, opts || {});
  if (!r.ok) throw new Error(r.status + ' ' + r.statusText);
  return r.json();
}

function showToast(msg, isError) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.style.display = 'block';
  t.style.background = isError ? '#c0392b' : '#333';
  setTimeout(() => t.style.display = 'none', 4000);
}

async function refresh() {
  let data;
  try {
    data = await fetchJSON('/api/status');
  } catch (e) {
    document.getElementById('log').textContent = 'Connection error: ' + e.message + '. Make sure port 9090 is allowed in Windows Firewall.';
    return;
  }
  const sched = document.getElementById('schedule');
  sched.innerHTML = data.schedule.map(s =>
    '<div class="sched-item">' +
      '<div class="time">' + s.time + '</div>' +
      '<div>' + s.label + '</div>' +
      '<div class="' + (s.status === 'Running' ? 'green' : s.status === 'Ready' ? 'yellow' : 'red') + '">' + s.status + '</div>' +
      '<div style="font-size:0.75em;color:#888">' + s.lastRun + '</div>' +
    '</div>'
  ).join('');
  document.getElementById('sceneCount').textContent = data.sceneCount;
  document.getElementById('totalPublished').textContent = data.totalPublished;
  document.getElementById('lastPost').textContent = data.lastPost || '---';
  document.getElementById('lastReel').textContent = data.lastReel || '---';
  document.getElementById('tokenStatus').textContent = data.tokenOk ? 'Active' : 'Expired';
  document.getElementById('ipDisplay').textContent = data.ip;
  document.getElementById('qrImg').src = 'https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=' + encodeURIComponent(data.ip);
  const logEl = document.getElementById('log');
  if (data.log) logEl.textContent = data.log;

  const sel = document.getElementById('reelSelector');
  if (data.scenes && sel.options.length === 0) {
    data.scenes.forEach(function(s) {
      const opt = document.createElement('option');
      opt.value = s.slug;
      opt.textContent = s.anime + ' - ' + s.title;
      sel.appendChild(opt);
    });
  }
}

async function runAction(action) {
  showToast('Running ' + action + '...');
  document.getElementById('log').textContent = 'Running ' + action + '...';
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({action}) });
    const data = await r.json();
    document.getElementById('log').textContent = data.output || data.error || 'Done';
    showToast(data.error ? 'Failed: ' + data.error : 'Completed!', !!data.error);
  } catch (e) {
    document.getElementById('log').textContent = 'Request failed: ' + e.message;
    showToast('Request failed', true);
  }
  refresh();
}

async function customReel() {
  const slug = document.getElementById('reelInput').value.trim() || document.getElementById('reelSelector').value;
  if (!slug) { showToast('Select or type a scene name', true); return; }
  showToast('Posting reel: ' + slug + '...');
  document.getElementById('log').textContent = 'Posting reel: ' + slug + '...';
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({action: 'custom-reel', slug: slug}) });
    const data = await r.json();
    document.getElementById('log').textContent = data.output || data.error || 'Done';
    showToast(data.error ? 'Failed' : 'Reel posted!', !!data.error);
  } catch (e) {
    document.getElementById('log').textContent = 'Request failed: ' + e.message;
    showToast('Request failed', true);
  }
  refresh();
}

async function customReelWithMusic() {
  const slug = document.getElementById('reelInput').value.trim() || document.getElementById('reelSelector').value;
  const music = document.getElementById('musicInput').value.trim();
  if (!slug) { showToast('Select or type a scene name', true); return; }
  if (!music) { showToast('Enter a music search query', true); return; }
  showToast('Posting reel with music...');
  document.getElementById('log').textContent = 'Posting ' + slug + ' with music: ' + music + '...';
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({action: 'custom-reel-music', slug: slug, music: music}) });
    const data = await r.json();
    document.getElementById('log').textContent = data.output || data.error || 'Done';
    showToast(data.error ? 'Failed' : 'Posted with music!', !!data.error);
  } catch (e) {
    document.getElementById('log').textContent = 'Request failed: ' + e.message;
    showToast('Request failed', true);
  }
  refresh();
}

async function customPost() {
  const anime = document.getElementById('postInput').value.trim();
  if (!anime) { showToast('Enter an anime name', true); return; }
  showToast('Fetching news for ' + anime + '...');
  document.getElementById('log').textContent = 'Fetching ' + anime + '...';
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({action: 'custom-post', anime: anime}) });
    const data = await r.json();
    document.getElementById('log').textContent = data.output || data.error || 'Done';
    showToast(data.error ? 'Failed' : 'Posted!', !!data.error);
  } catch (e) {
    document.getElementById('log').textContent = 'Request failed: ' + e.message;
    showToast('Request failed', true);
  }
  refresh();
}

refresh();
setInterval(refresh, 15000);
</script>
</body>
</html>"""


def _run_script(script: str, *args: str, timeout: int = 300) -> str:
    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    cmd = [python, str(ROOT / "scripts" / script), *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or "") + (r.stderr or "")
        return out[-3000:] if len(out) > 3000 else out
    except subprocess.TimeoutExpired:
        return "Command timed out"
    except Exception as e:
        return f"Error: {e}"


def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except Exception:
        return []


def _get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def _find_scene(query: str) -> str | None:
    query_lower = query.lower().replace(" ", "_")
    # exact slug match
    if query_lower in SCENES:
        return query_lower
    # partial slug match
    for slug in SCENES:
        if query_lower in slug:
            return slug
    # search by anime name or title
    for slug, scene in SCENES.items():
        if query_lower in scene.anime.lower() or query_lower in scene.text_overlay.lower():
            return slug
    return None


def _make_anilist_post(anime_name: str) -> str:
    """Fetch AniList data for an anime and create a post JSON, then publish."""
    try:
        trending = anilist.fetch_trending_anime()
        # search for matching anime in trending
        match = None
        name_lower = anime_name.lower()
        for a in trending:
            if name_lower in a.get("title", "").lower():
                match = a
                break
        if not match:
            # try episodes
            episodes = anilist.fetch_trending_recent_episodes()
            for ep in episodes:
                if name_lower in ep.get("anime_title", "").lower():
                    match = ep
                    break

        if not match:
            return f"No trending data found for '{anime_name}'"

        # build a post payload
        title = match.get("title", match.get("anime_title", anime_name))
        desc = match.get("description", match.get("summary", ""))
        import html
        desc = html.unescape(desc)[:200].replace("\n", " ").strip()

        ep_count = match.get("episodes") or match.get("total_episodes") or "?"
        score = match.get("average_score") or match.get("score") or "?"
        if isinstance(score, (int, float)):
            score = f"{score / 10:.1f}" if score > 10 else str(score)

        genres = match.get("genres", [])
        genre_str = ", ".join(genres[:3]) if genres else ""

        image_url = match.get("image_url") or match.get("cover_image") or match.get("image", "")

        caption_parts = [
            f"{title}",
            f"",
        ]
        if desc:
            caption_parts.append(desc)
        caption_parts.append(f"")
        if genre_str:
            caption_parts.append(f"Genres: {genre_str}")
        caption_parts.append(f"Episodes: {ep_count} | Score: {score}/10")
        caption_parts.append(f"")
        caption_parts.append(f"Follow for more anime updates!")

        post_data = {
            "image_url": image_url or "https://picsum.photos/1080/1080",
            "caption": "\n".join(caption_parts),
            "media_type": "IMAGE",
            "title": f"Anime Spotlight: {title}",
        }

        # write temp JSON and publish
        temp_json = ROOT / "output" / "_dashboard_custom_post.json"
        temp_json.write_text(json.dumps(post_data, indent=2), encoding="utf-8")
        out = _run_script("publish_post.py", str(temp_json), timeout=120)
        temp_json.unlink(missing_ok=True)
        return out
    except Exception as e:
        return f"Error creating post: {e}"


class Handler(BaseHTTPRequestHandler):

    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str):
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _append_log(self, action: str, output: str):
        log_path = ROOT / "output" / "dashboard_log.txt"
        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        entry = f"[{timestamp}] {action}:\n{output}\n"
        try:
            with log_path.open("a", encoding="utf-8") as f:
                f.write(entry)
        except Exception:
            pass

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._send_html(HTML)
            return

        if self.path == "/api/status":
            data = {}
            try:
                import csv
                r = subprocess.run(
                    ["schtasks", "/Query", "/FO", "CSV"],
                    capture_output=True, text=True, timeout=10,
                )
                tasks = []
                reader = csv.reader(io.StringIO(r.stdout))
                for row in reader:
                    if len(row) < 3:
                        continue
                    if "AnimeNewsDailyBatch" not in row[0]:
                        continue
                    name = row[0].replace("\\AnimeNewsDailyBatch_", "")
                    next_time = row[1]
                    tasks.append({
                        "label": name,
                        "time": next_time.split(" ")[1] if " " in next_time else next_time,
                        "status": row[2],
                        "lastRun": "N/A",
                    })
                data["schedule"] = tasks
            except Exception:
                data["schedule"] = []

            data["sceneCount"] = len(SCENES)

            posts = _load_jsonl(ROOT / "data" / "post_history.jsonl")
            data["totalPublished"] = len(posts)
            data["lastPost"] = posts[-1].get("title", "")[:50] + f" ({posts[-1].get('media_id','')})" if posts else ""

            try:
                with (ROOT / "output" / "reel_log.json").open(encoding="utf-8") as f:
                    reels = json.load(f)
                data["lastReel"] = f"{reels[-1]['title'][:40]} ({reels[-1]['media_id']})" if reels else ""
            except Exception:
                data["lastReel"] = ""

            from src.config import Settings
            s = Settings.from_env()
            data["tokenOk"] = bool(s.meta_access_token and len(s.meta_access_token) > 50)

            log_path = ROOT / "output" / "dashboard_log.txt"
            data["log"] = log_path.read_text(encoding="utf-8")[-2000:] if log_path.exists() else ""

            data["ip"] = f"http://{_get_local_ip()}:9090"
            data["scenes"] = [{"slug": k, "anime": v.anime, "title": v.text_overlay} for k, v in SCENES.items()]

            self._send_json(data)
            return

        self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        if self.path == "/api/run":
            length = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(length).decode()) if length else {}
            except Exception:
                body = {}
            action = body.get("action", "")

            try:
                if action == "post":
                    out = _run_script("publish_post.py")
                elif action == "reel":
                    slug = random.choice(list(SCENES.keys()))
                    out = _run_script("publish_scene_reel.py", slug)
                elif action == "custom-reel":
                    slug = body.get("slug", "").strip().lower().replace(" ", "_")
                    found = _find_scene(slug) if slug else None
                    if found:
                        out = _run_script("publish_scene_reel.py", found, timeout=300)
                    else:
                        out = f"Scene not found for '{slug}'. Available: {', '.join(sorted(SCENES.keys()))}"
                elif action == "custom-reel-music":
                    slug = body.get("slug", "").strip().lower().replace(" ", "_")
                    music = body.get("music", "").strip()
                    found = _find_scene(slug) if slug else None
                    if found and music:
                        out = _run_script("publish_scene_reel.py", found, "--music", music, timeout=300)
                    elif not found:
                        out = f"Scene not found for '{slug}'"
                    else:
                        out = "No music query provided"
                elif action == "custom-post":
                    anime = body.get("anime", "").strip()
                    if anime:
                        out = _make_anilist_post(anime)
                    else:
                        out = "No anime name provided"
                elif action == "batch-morning":
                    out = _run_script("run_daily_batch.py", "morning", timeout=600)
                elif action == "batch-late":
                    out = _run_script("run_daily_batch.py", "late", timeout=600)
                else:
                    out = f"Unknown action: {action}"
            except Exception as e:
                out = f"Error: {e}"

            self._append_log(action, out)
            self._send_json({"output": out[:3000]})
            return

        self._send_json({"error": "Not found"}, 404)

    def log_message(self, format, *args):
        pass


def main():
    ip = _get_local_ip()
    server = HTTPServer((HOST, PORT), Handler)
    print(f"\n  Dashboard at http://{ip}:{PORT}")
    print("  Open on your phone (same WiFi)")
    print("  Ctrl+C to stop\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
