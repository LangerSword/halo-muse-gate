"""Numeric frame checks: brightness bands, motion, and type legibility.

This environment cannot display images, so every visual claim is measured:
the renderer records each text element it draws, and this checker
re-rasterises that element's mask and verifies in the actual frame pixels
that (a) the ink is really there and (b) it contrasts with its local
background by at least MIN_CONTRAST luma.

Run: /usr/bin/python3.14 framecheck.py
"""
from __future__ import annotations

import numpy as np

from film import make_ctx, render_frame
from filmkit import gfx
from filmkit.palette import BEAT_LEN, H, W
from filmkit.score import Score

SCORE = "../out/score.wav"
MIN_CONTRAST = 40.0     # luma difference between ink and local background
MIN_PRESENT = 0.85      # fraction of ink pixels that must land on the text colour


def luma(frame_u8: np.ndarray) -> np.ndarray:
    f = frame_u8.astype(np.float32)
    return 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]


def check_element(lum: np.ndarray, rec) -> tuple[str, float, float]:
    """(label, presence, contrast) for one recorded text element."""
    text, kind, size, tracking, ox, oy, bbox, rgb, alpha = rec
    font_kind = "display" if kind == "hero" else kind
    mask, _ = gfx.text_layer(text, font_kind, size, tracking)
    bx0, by0, bx1, by1 = bbox
    sub = mask[by0:by1, bx0:bx1]
    h, w = sub.shape
    fh, fw = lum.shape
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(fw, ox + w), min(fh, oy + h)
    if x1 <= x0 or y1 <= y0:
        return (text, 0.0, 0.0)
    ink = sub[y0 - oy:y1 - oy, x0 - ox:x1 - ox] > 0.85
    if ink.sum() == 0:
        return (text, 0.0, 0.0)
    patch = lum[y0:y1, x0:x1]
    ink_peak = float(np.percentile(patch[ink], 80))
    ring = np.zeros_like(ink, dtype=bool)
    ring[2:h - 2, 2:w - 2] = True
    ring = ring & ~ink
    bg_l = float(np.median(patch[ring])) if ring.any() else 0.0
    expected = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    contrast = abs(ink_peak - bg_l)
    # presence: share of core ink clearly separated from the background
    sep = np.abs(patch[ink] - bg_l) > 0.4 * max(contrast, 1.0)
    return (text, float(sep.mean()), contrast)


def bbox_of(rec) -> tuple[int, int, int, int]:
    text, kind, size, tracking, ox, oy, bbox, rgb, alpha = rec
    bx0, by0, bx1, by1 = bbox
    return (ox + bx0, oy + by0, ox + bx1, oy + by1)


def overlap_warnings(recs) -> list[str]:
    """Elements that collide: a headline swallowed by another big element."""
    boxes = [(bbox_of(r), r[0]) for r in recs]
    out = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            (a, ta), (b, tb) = boxes[i], boxes[j]
            ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
            iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            if ix == 0 or iy == 0:
                continue
            inter = ix * iy
            area_a = (a[2] - a[0]) * (a[3] - a[1])
            area_b = (b[2] - b[0]) * (b[3] - b[1])
            frac = inter / max(1, min(area_a, area_b))
            if frac > 0.25:
                out.append(f"overlap {frac:.2f}: {ta[:24]!r} x {tb[:24]!r}")
    return out


def out_of_safe(rec, margin: int = 60) -> bool:
    x0, y0, x1, y1 = bbox_of(rec)
    return x0 < margin or y0 < margin or x1 > W - margin or y1 > H - margin


def main() -> None:
    score = Score(SCORE)
    ctx = make_ctx(score)
    print("beat  frame  mean_lum  p05  p95  spread  motion  type")
    weak_all: list[tuple[float, int, str]] = []
    for beat in range(12):
        frame_no = beat * BEAT_LEN + 70
        gfx.record_enable()
        img = render_frame(frame_no, ctx)
        recs = gfx.record_take()
        lum = luma(img)
        mean = float(lum.mean())
        p05, p95 = (float(v) for v in np.percentile(lum, (5, 95)))
        nxt = render_frame(frame_no + 1, ctx)
        motion = float(np.abs(nxt.astype(np.int16) - img.astype(np.int16)).mean())
        del nxt
        results = [check_element(lum, r) for r in recs]
        weak = [(t, p, c) for (t, p, c) in results
                if p < MIN_PRESENT or c < MIN_CONTRAST]
        for (t, p, c) in weak:
            weak_all.append((p, beat, t[:28]))
        for r in recs:
            if out_of_safe(r):
                print(f"       OUT OF SAFE AREA: {r[0][:40]!r} bbox={bbox_of(r)}")
        for warning in overlap_warnings(recs):
            print(f"       {warning}")
        print(f"{beat:4d} {frame_no:6d}  {mean:8.1f} {p05:4.0f} {p95:4.0f}  "
              f"{p95 - p05:8.1f} {motion:6.2f}  {len(results)} elems, {len(weak)} weak")
        for (t, p, c) in weak[:4]:
            print(f"       weak: {t[:40]!r} presence={p:.2f} contrast={c:.0f}")
        del img
    if weak_all:
        print("WEAK ELEMENTS:")
        for p, beat, t in sorted(weak_all)[:12]:
            print(f"  beat {beat:2d} presence={p:.2f} {t!r}")
    else:
        print("all recorded type elements present and legible")


if __name__ == "__main__":
    main()
