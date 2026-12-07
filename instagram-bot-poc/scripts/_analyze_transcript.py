"""Analyze transcript and speaking style from captions."""
import json, os

# Load captions
with open(r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output\captions.en.json3", "r") as f:
    data = json.load(f)

events = data.get("events", [])

# Extract transcript with timestamps
segments = []
for e in events:
    start = e.get("tStartMs", 0) / 1000
    segs = e.get("segs", [])
    words = []
    for s in segs:
        if "utf8" in s:
            words.append(s["utf8"].strip())
    text = " ".join(words).strip()
    if text:
        dur = e.get("dDurationMs", 0) / 1000
        segments.append((start, dur, text))

# Print full transcript
print("=== FULL TRANSCRIPT ===")
for start, dur, text in segments:
    end = start + dur
    print(f"[{start:6.1f}s-{end:6.1f}s] {text}")

# Focus on 58s+ segment
print(f"\n\n=== FROM 58s ONWARD ===")
for start, dur, text in segments:
    if start >= 58:
        end = start + dur
        print(f"[{start:6.1f}s-{end:6.1f}s] {text}")

# Analyze speaking style from text
print(f"\n\n=== STYLE ANALYSIS ===")
sentences = []
current = []
for start, dur, text in segments:
    current.append(text)
    if text.endswith((".", "!", "?")):
        sentences.append(" ".join(current))
        current = []
if current:
    sentences.append(" ".join(current))

print(f"Number of sentences: {len(sentences)}")
total_words = sum(len(s.split()) for s in sentences)
print(f"Total words: {total_words}")
print(f"Avg words per sentence: {total_words / len(sentences):.1f}")

# Words per minute
if segments:
    total_dur = segments[-1][0] + segments[-1][1] - segments[0][0]
    wpm = total_words / (total_dur / 60)
    print(f"Words per minute: {wpm:.0f}")
    print(f"Total duration: {total_dur:.1f}s")

# Analyze sentence structure
print("\n=== SENTENCE STRUCTURE (first 20) ===")
for i, s in enumerate(sentences[:20]):
    word_count = len(s.split())
    print(f"  {i+1}. ({word_count}w) {s}")
