"""Benchmark a typical composite frame; prints ms per stage.

Run: /usr/bin/python3.14 bench.py [path/to/score.wav]
"""
from __future__ import annotations

import sys
import time

import numpy as np

from filmkit import backdrop, gfx
from filmkit.palette import ACCENT, H, INK, MUTED, PAPER, SUCCESS, W
from filmkit.score import Score

SCORE = sys.argv[1] if len(sys.argv) > 1 else "out/score.wav"


def timed(name: str, fn):
    t0 = time.perf_counter()
    out = fn()
    dt = (time.perf_counter() - t0) * 1000
    print(f"{name:24s} {dt:8.1f} ms")
    return out


def main():
    score = Score(SCORE)
    env = score.envelope(1200)
    frame_no = 137
    t = frame_no / 30.0
    print(f"envelope mean {env.mean():.3f} max {env.max():.3f}")

    frame = timed("radial_bg", lambda: backdrop.radial_bg(960, 480, 900, (30, 32, 40), INK))
    grid_a = timed("perspective_grid", lambda: backdrop.perspective_grid(t, scroll=t * 0.6))
    frame = timed("mix grid", lambda: gfx.mix(frame, np.broadcast_to(
        np.asarray(MUTED, np.float32), (H, W, 3)), grid_a))
    part = timed("particles", lambda: backdrop.particles(t, frame_no, 260))
    frame = timed("mix particles", lambda: gfx.mix(frame, np.full((H, W, 3), 200, np.float32), part))
    glow = timed("glow mask+blur", lambda: gfx.glow(gfx.circle_mask(960, 540, 260), 60))
    frame = timed("mix_add glow", lambda: gfx.mix_add(
        frame, np.broadcast_to(np.asarray(ACCENT, np.float32), (H, W, 3)), glow))
    wave = timed("waveform_band", lambda: backdrop.waveform_band(score, t))
    frame = timed("mix_add wave", lambda: gfx.mix_add(frame, wave, 1.0))
    frame = timed("text", lambda: (gfx.draw_text(frame, "retry", 960, 400, "display", 220,
                                                PAPER, tracking=-4, anchor="center"), frame)[1])
    frame = timed("grain", lambda: backdrop.grain(frame, frame_no))
    frame = timed("vignette", lambda: backdrop.vignette(frame))
    out = timed("to_uint8", lambda: gfx.to_uint8(frame))
    print("shape", out.shape, "dtype", out.dtype)


if __name__ == "__main__":
    main()
