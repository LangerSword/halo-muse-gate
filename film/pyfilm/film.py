"""Render the 40-second recovery film: 1200 frames, 1920x1080, 30 fps.

Every frame is drawn with numpy + Pillow and piped as raw RGB into ffmpeg.
The film is a pure function of the frame number: same input, same pixels.

Usage:
    /usr/bin/python3.14 film.py render [--limit N] [--out PATH]
    /usr/bin/python3.14 film.py still FRAME [--out PATH]
    /usr/bin/python3.14 film.py measure [--frames N]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from filmkit import backdrop, gfx, scenes
from filmkit.palette import (BEAT_LEN, FPS, H, INK, N_FRAMES, PAPER, W)
from filmkit.score import Score

HERE = Path(__file__).resolve().parent
SCORE_PATH = HERE.parent / "out" / "score.wav"
OUT_MP4 = HERE / "out" / "recovery-pyfilm.mp4"


def paper_soft_field() -> np.ndarray:
    """A warm paper ground with a soft light falloff, computed once (small)."""
    w, h = W // 4, H // 4
    ys = np.arange(h, dtype=np.float32)[:, None] / h
    xs = np.arange(w, dtype=np.float32)[None, :] / w
    d = ((xs - 0.5) ** 2 * 1.0 + (ys - 0.42) ** 2 * 1.6)
    a = np.exp(-d * 1.6).astype(np.float32)
    paper = np.asarray(PAPER, np.float32)
    shade = np.asarray((226, 222, 213), np.float32)
    small = shade + (paper - shade) * a[..., None]
    return gfx.upscale(small).astype(np.float32)


def make_ctx(score: Score) -> scenes.Ctx:
    env = score.envelope(N_FRAMES)
    return scenes.Ctx(score=score, env=env,
                      paper_soft=paper_soft_field(),
                      ink_soft=np.asarray(INK, np.float32))


def render_frame(frame_no: int, ctx: scenes.Ctx) -> np.ndarray:
    """Draw one frame (uint8 HxWx3) as a pure function of its number."""
    beat = min(len(scenes.SCENES) - 1, frame_no // BEAT_LEN)
    p = (frame_no % BEAT_LEN) / BEAT_LEN
    t = frame_no / FPS
    frame = scenes.SCENES[beat](frame_no, p, t, ctx)
    # a short dip at every beat boundary keeps the cuts breathing
    edge = min(frame_no % BEAT_LEN, BEAT_LEN - 1 - frame_no % BEAT_LEN)
    if edge < 3:
        frame *= 0.82 + 0.06 * edge
    backdrop.grain(frame, frame_no, amount=8.0)
    backdrop.vignette(frame, strength=0.5)
    return gfx.to_uint8(frame)


def render(limit: int | None, out: Path) -> float:
    score = Score(SCORE_PATH)
    ctx = make_ctx(score)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = N_FRAMES if limit is None else min(limit, N_FRAMES)
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
    ]
    if limit is None:
        cmd += ["-i", str(SCORE_PATH), "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(out)]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-pix_fmt", "yuv420p", str(out)]
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    sink = proc.stdin
    try:
        for i in range(n):
            frame = render_frame(i, ctx)
            sink.write(frame.tobytes())
            del frame
            if i % 30 == 0 or i == n - 1:
                dt = time.perf_counter() - t0
                print(f"frame {i + 1}/{n}  {dt / (i + 1):.3f} s/frame  "
                      f"elapsed {dt:.1f}s", flush=True)
    finally:
        sink.close()
        rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed with exit code {rc}")
    return (time.perf_counter() - t0) / n


def still(frame_no: int, out: Path) -> Path:
    from PIL import Image
    score = Score(SCORE_PATH)
    ctx = make_ctx(score)
    img = render_frame(frame_no, ctx)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--out", type=Path, default=OUT_MP4)
    s = sub.add_parser("still")
    s.add_argument("frame", type=int)
    s.add_argument("--out", type=Path, default=HERE / "out" / "still.png")
    m = sub.add_parser("measure")
    m.add_argument("--frames", type=int, default=20)
    args = ap.parse_args()

    if args.cmd == "render":
        spf = render(args.limit, args.out)
        print(f"done: {args.out}  ({spf:.3f} s/frame)")
    elif args.cmd == "still":
        print(still(args.frame, args.out))
    elif args.cmd == "measure":
        # time frames spread across every beat (no encode) to extrapolate honestly
        score = Score(SCORE_PATH)
        ctx = make_ctx(score)
        render_frame(0, ctx)  # warm caches
        picks = [b * BEAT_LEN + 50 for b in range(12)] + [b * BEAT_LEN + 75 for b in range(12)]
        picks = picks[:args.frames]
        t0 = time.perf_counter()
        for i in picks:
            f = render_frame(i, ctx)
            del f
        dt = (time.perf_counter() - t0) / len(picks)
        print(f"{dt:.3f} s/frame over {len(picks)} frames across 12 beats  "
              f"-> {dt * N_FRAMES / 60:.2f} min for {N_FRAMES} frames")


if __name__ == "__main__":
    main()
