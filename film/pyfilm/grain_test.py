"""Experiment: how much grain survives encode at different crf / grain amounts.

Renders 30 frames of beat 2, encodes each variant, decodes it back and measures
the mean per-frame luma difference (YDIF). Prints a table.
"""
from __future__ import annotations

import subprocess

import numpy as np

from film import make_ctx
from filmkit import backdrop, scenes
from filmkit.palette import FPS, H, W
from filmkit.score import Score

F0, N = 250, 30


def raw_frames(grain_amount: float) -> list[np.ndarray]:
    ctx = make_ctx(Score("../out/score.wav"))
    out = []
    for f in range(F0, F0 + N):
        beat = f // 100
        p = (f % 100) / 100
        t = f / FPS
        frame = scenes.SCENES[beat](f, p, t, ctx)
        backdrop.grain(frame, f, amount=grain_amount)
        backdrop.vignette(frame, strength=0.5)
        out.append(frame.astype(np.uint8))
    return out


def encode(frames: list[np.ndarray], crf: int, preset: str) -> bytes:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-movflags", "frag_keyframe+empty_moov",
           "-f", "mp4", "-"]
    data = b"".join(f.tobytes() for f in frames)
    res = subprocess.run(cmd, input=data, capture_output=True, check=True)
    return res.stdout


def decoded_y(frames: list[np.ndarray], crf: int, preset: str) -> np.ndarray:
    blob = encode(frames, crf, preset)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "-",
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    res = subprocess.run(cmd, input=blob, capture_output=True, check=True)
    arr = np.frombuffer(res.stdout, dtype=np.uint8)
    return arr.reshape(-1, H, W).astype(np.float32)


def main() -> None:
    for grain_amount, crf, preset in [(8, 18, "medium"), (8, 17, "medium"),
                                      (8, 16, "medium"), (10, 18, "medium")]:
        frames = raw_frames(grain_amount)
        blob = encode(frames, crf, preset)
        ys = decoded_y(frames, crf, preset)
        diffs = [float(np.abs(ys[i + 1] - ys[i]).mean()) for i in range(len(ys) - 1)]
        mbps = len(blob) * 8 / len(frames) * FPS / 1e6
        print(f"grain={grain_amount:2d} crf={crf} preset={preset:8s} "
              f"decoded YDIF mean={np.mean(diffs):.2f} median={np.median(diffs):.2f}  "
              f"~{mbps:.1f} Mbps")
        del frames, ys


if __name__ == "__main__":
    main()
