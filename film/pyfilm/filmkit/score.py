"""Score analysis: read score.wav once, build a per-frame envelope.

Uses only the stdlib ``wave`` module plus numpy. The envelope is the RMS of
the frame's audio window (music is 48 kHz stereo, film is 30 fps), smoothed
and normalised to 0..1 so the waveform can react to it.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .palette import FPS


class Score:
    """Per-frame loudness envelope of a WAV file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        with wave.open(str(self.path), "rb") as wav:
            if wav.getsampwidth() != 2:
                raise ValueError(f"expected 16-bit PCM, got {wav.getsampwidth() * 8}-bit")
            self.rate = wav.getframerate()
            self.channels = wav.getnchannels()
            raw = wav.readframes(wav.getnframes())
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if self.channels > 1:
            samples = samples.reshape(-1, self.channels).mean(axis=1)
        self.samples = samples
        self.duration = len(samples) / self.rate

    def envelope(self, n_frames: int) -> np.ndarray:
        """RMS loudness for each film frame, smoothed, normalised to 0..1."""
        per_frame = self.rate / FPS
        out = np.zeros(n_frames, dtype=np.float32)
        n = len(self.samples)
        for i in range(n_frames):
            a = int(i * per_frame)
            b = min(n, int((i + 1) * per_frame))
            if b > a:
                seg = self.samples[a:b]
                out[i] = float(np.sqrt(np.mean(seg * seg)))
            elif a < n:
                out[i] = abs(float(self.samples[min(a, n - 1)]))
        # smooth: 5-frame moving average, then normalise against a high percentile
        kernel = np.ones(5, dtype=np.float32) / 5.0
        out = np.convolve(out, kernel, mode="same")
        peak = float(np.percentile(out, 98.5)) or 1.0
        out = np.clip(out / peak, 0.0, 1.0)
        # gamma to make quiet passages still visible
        return np.power(out, 0.7).astype(np.float32)

    def waveform(self, n_points: int, t0: float, t1: float) -> np.ndarray:
        """Signed waveform (signed peak per bucket) between two times, for a scope line."""
        a = int(t0 * self.rate)
        b = int(t1 * self.rate)
        seg = self.samples[max(0, a):max(0, b)]
        if len(seg) < n_points:
            seg = np.pad(seg, (0, n_points - len(seg)))
        edges = np.linspace(0, len(seg), n_points + 1).astype(int)
        out = np.zeros(n_points, dtype=np.float32)
        for i in range(n_points):
            bucket = seg[edges[i]:edges[i + 1]]
            if len(bucket):
                j = int(np.argmax(np.abs(bucket)))
                out[i] = bucket[j]
        return out
