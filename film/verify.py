#!/usr/bin/env python3
"""Verify the rendered film: duration, per-beat OCR, and the luminance floor.

    python3 film/verify.py

Fails loudly. The skill's lesson is that a film can pass every text check and still be a
black rectangle, so the luminance check is part of the gate, not an afterthought.
"""
import json
import re
import subprocess
import sys

from PIL import Image

FILM = sys.argv[1] if len(sys.argv) > 1 else "film/out/film.mp4"
scenes = json.load(open("film/scenes.json"))["scenes"]


def run(*a):
    return subprocess.run(a, capture_output=True, text=True)


probe = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                      FILM).stdout)
v = [s for s in probe["streams"] if s["codec_type"] == "video"]
total = sum(s["dur"] for s in scenes)
bad = []
if len(v) != 1:
    bad.append(f"streams: {len(v)} video")
else:
    v = v[0]
    for k, want in (("codec_name", "h264"), ("width", 1920), ("height", 1080), ("pix_fmt", "yuv420p")):
        if v.get(k) != want:
            bad.append(f"{k}={v.get(k)} != {want}")
if abs(float(probe["format"]["duration"]) - total) > 0.3:
    bad.append(f"duration {probe['format']['duration']} != {total:.1f}")

print(f"{'beat':5}{'OCR':>5}{'mean L':>8}{'%<L20':>7}  expects")
t = 0.0
for s in scenes:
    at = t + s["dur"] * 0.7
    png = f"/tmp/vf_{s['id']}.png"
    run("ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", FILM, "-frames:v", "1", png)
    im = Image.open(png).convert("RGB").resize((320, 180))
    px = list(im.getdata())
    n = len(px)
    lum = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in px]
    mean = sum(lum) / n
    dark = 100 * sum(1 for x in lum if x < 20) / n

    got = ""
    for psm in ("6", "11", "3"):
        got += "".join(run("tesseract", png, "stdout", "--psm", psm).stdout.lower().split())
    got = re.sub(r"[^a-z0-9]", "", got)
    missing = [e for e in s["expect"] if re.sub(r"[^a-z0-9]", "", e.lower()) not in got]
    ocr = "ok" if not missing else "MISS"
    print(f"{s['id']:5}{ocr:>5}{mean:8.0f}{dark:7.0f}  {s['expect']}")
    if missing:
        bad.append(f"{s['id']} OCR missing {missing}")
    if dark > 60 and mean < 40:
        bad.append(f"{s['id']} too dark: mean {mean:.0f}, {dark:.0f}% below L20")
    t += s["dur"]

print("\n" + ("PASS" if not bad else "FAIL:\n  " + "\n  ".join(bad)))
sys.exit(1 if bad else 0)
