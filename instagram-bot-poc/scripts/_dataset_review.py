"""Generate an HTML review page to inspect auto-labeled frames."""
from pathlib import Path
import random
import shutil

good_dir = Path("data/vision_dataset/labeled/good")
bad_dir = Path("data/vision_dataset/labeled/bad")
review_dir = Path("data/vision_dataset/review")
review_dir.mkdir(exist_ok=True)

# Get all files
good_files = list(good_dir.iterdir())
bad_files = list(bad_dir.iterdir())

print(f"Total: {len(good_files)} good, {len(bad_files)} bad")

# Create subdirs
good_sample_dir = review_dir / "good"
bad_sample_dir = review_dir / "bad"
good_sample_dir.mkdir(exist_ok=True)
bad_sample_dir.mkdir(exist_ok=True)

# Copy random 50 from each
random.seed(42)
for f in random.sample(good_files, min(50, len(good_files))):
    shutil.copy2(f, good_sample_dir / f.name)
for f in random.sample(bad_files, min(50, len(bad_files))):
    shutil.copy2(f, bad_sample_dir / f.name)

print(f"Copied {len(list(good_sample_dir.iterdir()))} good, {len(list(bad_sample_dir.iterdir()))} bad to review/")

# Generate HTML
html_parts = ["""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Frame Review</title>
<style>
body { font-family: sans-serif; margin: 20px; }
h2 { margin-top: 30px; }
.grid { display: flex; flex-wrap: wrap; gap: 10px; }
.frame { width: 200px; border: 2px solid #ccc; border-radius: 6px; overflow: hidden; }
.frame img { width: 100%; display: block; }
.frame .label { padding: 4px 8px; font-size: 11px; color: white; text-align: center; }
.good .label { background: #22c55e; }
.bad .label { background: #ef4444; }
</style></head><body>
<h1>Auto-Labeled Frame Review</h1>
<p>Bad = black frames, transitions, credits, solid colors, manga panels.</p>
<p>If >20% are wrong, tell me and I'll adjust the heuristic thresholds.</p>
"""]

for cls_name, cls_dir, color in [("GOOD (action/scene content)", good_sample_dir, "green"),
                                   ("BAD (black/transition/blank)", bad_sample_dir, "red")]:
    html_parts.append(f'<h2 style="color:{color}">{cls_name}</h2><div class="grid">')
    for f in sorted(cls_dir.iterdir()):
        rel_dir = "good" if cls_name.startswith("GOOD") else "bad"
        html_parts.append(
            f'<div class="frame {rel_dir}">'
            f'<img src="{rel_dir}/{f.name}" loading="lazy"/>'
            f'<div class="label">{f.stem[:40]}</div></div>'
        )
    html_parts.append('</div>')

html_parts.append("</body></html>")

# Write HTML relative to review dir
with open(review_dir / "review.html", "w") as f:
    f.write("\n".join(html_parts))

print(f"Review page: data/vision_dataset/review/review.html")
print("Open in browser to inspect.")
