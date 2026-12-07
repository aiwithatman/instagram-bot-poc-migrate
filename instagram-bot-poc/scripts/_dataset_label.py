"""Auto-label frames as good/bad using image heuristics.
- good: anime scene content (action, characters, backgrounds)
- bad: black frames, transitions, credits, solid colors, manga panels

Saves to data/vision_dataset/labeled/good/ and labeled/bad/
"""
from pathlib import Path
import cv2
import numpy as np
import shutil

frames_dir = Path("data/vision_dataset/raw_frames")
good_dir = Path("data/vision_dataset/labeled/good")
bad_dir = Path("data/vision_dataset/labeled/bad")
good_dir.mkdir(parents=True, exist_ok=True)
bad_dir.mkdir(parents=True, exist_ok=True)

frame_paths = list(frames_dir.rglob("*.jpg"))
print(f"Total frames: {len(frame_paths)}")

stats = {"good": 0, "bad": 0, "skipped": 0}

for fp in frame_paths:
    img = cv2.imread(str(fp))
    if img is None:
        stats["skipped"] += 1
        continue
    
    h, w = img.shape[:2]
    if h < 50 or w < 50:
        # Too small, skip
        stats["skipped"] += 1
        continue
    
    # Compute heuristics
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean_brightness = gray.mean()
    std_brightness = gray.std()
    
    # Edge detection
    edges = cv2.Canny(gray, 50, 150)
    edge_density = edges.sum() / (h * w * 255)
    
    # Color variance (HSV hue spread)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hue = hsv[:,:,0].flatten()
    # Only consider non-black/non-white pixels for hue variance
    sat = hsv[:,:,1].flatten()
    val = hsv[:,:,2].flatten()
    valid_mask = (sat > 30) & (val > 30) & (val < 225)
    if valid_mask.sum() > 100:
        hue_valid = hue[valid_mask]
        hue_spread = np.std(hue_valid)
    else:
        hue_spread = 0
    
    # Decision logic
    is_bad = False
    
    # Black frame
    if mean_brightness < 15 and std_brightness < 20:
        is_bad = True
    
    # White/overexposed frame  
    if mean_brightness > 240 and std_brightness < 15:
        is_bad = True
    
    # Solid color / flat frame
    if std_brightness < 10 and edge_density < 0.01:
        is_bad = True
    
    # No edges at all (blank)
    if edge_density < 0.001:
        is_bad = True
    
    # Sparse edges + low color = manga panel or credits
    if edge_density < 0.01 and hue_spread < 20:
        is_bad = True
    
    # Very dark with low edges
    if mean_brightness < 30 and edge_density < 0.02:
        is_bad = True
    
    label = "bad" if is_bad else "good"
    target_dir = good_dir if label == "good" else bad_dir
    
    # Use unique filename: video_source_frame_number
    rel = fp.relative_to(frames_dir)
    out_name = str(rel).replace("\\", "_").replace("/", "_")
    shutil.copy2(fp, target_dir / out_name)
    stats[label] += 1

print(f"Labeled: {stats['good']} good, {stats['bad']} bad, {stats['skipped']} skipped")
print(f"Good dir: {len(list(good_dir.iterdir()))} files")
print(f"Bad dir: {len(list(bad_dir.iterdir()))} files")

# Show sample filenames
print("\nSample good frames:")
for f in sorted(list(good_dir.iterdir()))[:5]:
    print(f"  {f.name}")
print("\nSample bad frames:")
for f in sorted(list(bad_dir.iterdir()))[:5]:
    print(f"  {f.name}")
