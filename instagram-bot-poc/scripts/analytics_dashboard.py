"""Live Instagram analytics dashboard — followers, engagement, and post insights."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from tkinter import ttk
import tkinter as tk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

import requests
from src.config import Settings

REFRESH_MS = 60_000
SNAPSHOT_PATH = ROOT / "data" / "follower_snapshot.json"
ALERT_LOG = ROOT / "data" / "follower_alerts.log"


def api_config():
    s = Settings.from_env()
    # Use META_ACCESS_TOKEN (EAA) — still valid; IG_TOKEN is expired
    return s.meta_access_token, s.ig_user_id, s.graph_api_version


def fetch_follower_count() -> int:
    token, uid, ver = api_config()
    url = f"https://graph.facebook.com/{ver}/{uid}?fields=followers_count&access_token={token}"
    return requests.get(url, timeout=15).json().get("followers_count", 0)


def fetch_recent_media(limit=20) -> list[dict]:
    token, uid, ver = api_config()
    url = f"https://graph.facebook.com/{ver}/{uid}/media"
    params = {
        "fields": "id,media_type,like_count,comments_count,timestamp",
        "limit": limit,
        "access_token": token,
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json().get("data", [])


def fetch_insights_for(media_id: str) -> dict:
    token, uid, ver = api_config()
    url = f"https://graph.facebook.com/{ver}/{media_id}/insights"
    metrics = "reach,likes,comments,saved,shares,total_interactions"
    r = requests.get(url, params={"metric": metrics, "access_token": token}, timeout=15)
    if not r.ok:
        return {}
    data = r.json().get("data", [])
    return {row["name"]: row["values"][0]["value"] for row in data}


def load_snapshot() -> dict | None:
    if SNAPSHOT_PATH.exists():
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    return None


def load_alert_history() -> list[str]:
    if ALERT_LOG.exists():
        lines = ALERT_LOG.read_text(encoding="utf-8").strip().splitlines()
        return lines[-10:]
    return []


def fmt(val):
    if val is None or val == 0 or val == "0":
        return "—"
    try:
        return f"{int(val):,}"
    except (ValueError, TypeError):
        return str(val)


class AnalyticsDashboard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Anime News Daily — Analytics Dashboard")
        self.root.geometry("1100x740")
        self.root.configure(bg="#1a1a2e")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("dark.TFrame", background="#1a1a2e")
        style.configure("card.TFrame", background="#16213e", relief="flat", borderwidth=0)
        style.configure("metric.TLabel", background="#16213e", foreground="#ffffff",
                        font=("Segoe UI", 28, "bold"))
        style.configure("small.TLabel", background="#16213e", foreground="#2ecc71",
                        font=("Segoe UI", 14))
        style.configure("sub.TLabel", background="#16213e", foreground="#a0a0b0",
                        font=("Segoe UI", 10))
        style.configure("header.TLabel", background="#1a1a2e", foreground="#e94560",
                        font=("Segoe UI", 18, "bold"))
        style.configure("status.TLabel", background="#1a1a2e", foreground="#a0a0b0",
                        font=("Segoe UI", 9))
        style.configure("Treeview", background="#16213e", foreground="#ffffff",
                        fieldbackground="#0f3460", rowheight=28, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#0f3460", foreground="#e94560",
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#e94560")])

        self.main_frame = ttk.Frame(self.root, style="dark.TFrame")
        self.main_frame.pack(fill="both", expand=True, padx=16, pady=12)

        self._build_header()
        self._build_stats_row()
        self._build_table()
        self._build_footer()

        self.refresh_data()
        self.root.after(REFRESH_MS, self.auto_refresh)
        self.root.mainloop()

    def _build_header(self):
        h = ttk.Frame(self.main_frame, style="dark.TFrame")
        h.pack(fill="x", pady=(0, 12))
        ttk.Label(h, text="📊 LIVE ANALYTICS", style="header.TLabel").pack(side="left")
        self.last_update_label = ttk.Label(h, text="", style="status.TLabel")
        self.last_update_label.pack(side="right", padx=8)
        ttk.Button(h, text="↻ Refresh", command=self.refresh_data).pack(side="right", padx=4)

    def _build_stats_row(self):
        cards_data = [
            ("fol_var", "👥 Followers"),
            ("pos_var", "📬 Posts"),
            ("lk_var", "❤️ Likes (7d)"),
            ("cm_var", "💬 Comments (7d)"),
            ("int_var", "📊 Engagement (7d)"),
        ]
        self.vars = {}
        cframe = ttk.Frame(self.main_frame, style="dark.TFrame")
        cframe.pack(fill="x", pady=(0, 12))
        for attr, label in cards_data:
            card = ttk.Frame(cframe, style="card.TFrame", padding=12)
            card.pack(side="left", fill="x", expand=True, padx=4)
            ttk.Label(card, text=label, style="sub.TLabel").pack(anchor="w")
            var = tk.StringVar(value="—")
            self.vars[attr] = var
            ttk.Label(card, textvariable=var, style="metric.TLabel").pack(anchor="w", pady=(4, 0))

        # Insights row (may be null — show separately)
        ins_frame = ttk.Frame(self.main_frame, style="dark.TFrame")
        ins_frame.pack(fill="x", pady=(0, 8))
        self.ins_label = ttk.Label(ins_frame, text="", style="sub.TLabel")
        self.ins_label.pack(anchor="w")

    def _build_table(self):
        tf = ttk.Frame(self.main_frame, style="dark.TFrame")
        tf.pack(fill="both", expand=True)
        ttk.Label(tf, text="Recent Posts", style="sub.TLabel",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))

        cols = ("caption", "type", "likes", "comments", "reach", "saved", "shares")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=14)
        cfg = {"caption": ("Caption", 340), "type": ("Type", 55),
               "likes": ("Likes", 60), "comments": ("Comments", 70),
               "reach": ("Reach", 70), "saved": ("Saves", 60), "shares": ("Shares", 60)}
        for c, (h, w) in cfg.items():
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="center")

        vsb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _build_footer(self):
        f = ttk.Frame(self.main_frame, style="dark.TFrame")
        f.pack(fill="x", pady=(8, 0))
        self.fol_trend = tk.StringVar(value="")
        ttk.Label(f, textvariable=self.fol_trend, style="status.TLabel").pack(side="left")
        self.alert_label = ttk.Label(f, text="", style="status.TLabel")
        self.alert_label.pack(side="right")

    def refresh_data(self):
        # Followers
        try:
            followers = fetch_follower_count()
        except Exception:
            followers = 0
        snap = load_snapshot()
        prev = snap.get("followers_count", followers) if snap else followers
        diff = followers - prev
        self.vars["fol_var"].set(str(followers))
        if diff > 0:
            self.fol_trend.set(f"📈 +{diff} since last check")
        elif diff < 0:
            self.fol_trend.set(f"📉 {diff} since last check")
        else:
            self.fol_trend.set("— No change")

        # Media
        try:
            items = fetch_recent_media(20)
        except Exception:
            items = []

        self.vars["pos_var"].set(str(len(items)))

        # Compute totals from media-level counts (always available)
        total_likes = sum(int(i.get("like_count", 0) or 0) for i in items[:14])
        total_comments = sum(int(i.get("comments_count", 0) or 0) for i in items[:14])

        # Try insights (may be null) — only for show
        insights_ok = 0
        total_reach = 0
        total_saved = 0
        total_shares = 0
        enriched = []
        for item in items:
            row = {
                "id": item["id"],
                "type": item.get("media_type", "?"),
                "caption": (item.get("caption") or "")[:55],
                "likes": int(item.get("like_count", 0) or 0),
                "comments": int(item.get("comments_count", 0) or 0),
                "reach": "—",
                "saved": "—",
                "shares": "—",
            }
            try:
                ins = fetch_insights_for(item["id"])
                if ins:
                    insights_ok += 1
                    row["reach"] = fmt(ins.get("reach"))
                    row["saved"] = fmt(ins.get("saved"))
                    row["shares"] = fmt(ins.get("shares"))
                    total_reach += int(ins.get("reach", 0) or 0)
                    total_saved += int(ins.get("saved", 0) or 0)
                    total_shares += int(ins.get("shares", 0) or 0)
            except Exception:
                pass
            enriched.append(row)

        self.vars["lk_var"].set(f"{total_likes:,}" if total_likes else "0")
        self.vars["cm_var"].set(f"{total_comments:,}" if total_comments else "0")

        eng = total_likes + total_comments
        self.vars["int_var"].set(f"{eng:,}" if eng else "0")

        ins_msg = f"✓ Insights available for {insights_ok}/{len(items)} posts"
        if insights_ok == 0:
            ins_msg += " — reach/saves/shares only appear after Meta processes them (may take hours)"
        self.ins_label.config(text=ins_msg)

        # Table
        for row in self.tree.get_children():
            self.tree.delete(row)
        for r in enriched:
            self.tree.insert("", "end", values=(
                r["caption"], r["type"][:6],
                r["likes"] or "—", r["comments"] or "—",
                r["reach"], r["saved"], r["shares"],
            ))

        alerts = load_alert_history()
        if alerts:
            self.alert_label.config(text=f"⚠️ {alerts[-1][:80]}")

        self.last_update_label.config(text=f"Updated: {datetime.now():%H:%M:%S}")

    def auto_refresh(self):
        self.refresh_data()
        self.root.after(REFRESH_MS, self.auto_refresh)


if __name__ == "__main__":
    AnalyticsDashboard()
