"""Motion utilities: easing, deterministic pseudo-noise, beat timing."""
from __future__ import annotations

import math

import numpy as np

from .palette import BEAT_LEN, N_BEATS


# --- easing -------------------------------------------------------------------

def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


def ease_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def ease_in_cubic(x: float) -> float:
    x = clamp01(x)
    return x ** 3


def ease_in_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out_expo(x: float) -> float:
    x = clamp01(x)
    return 1.0 if x >= 1.0 else 1.0 - 2 ** (-10 * x)


def ease_out_back(x: float, overshoot: float = 1.70158) -> float:
    x = clamp01(x)
    c3 = overshoot + 1
    return 1 + c3 * (x - 1) ** 3 + overshoot * (x - 1) ** 2


def ease_out_quint(x: float) -> float:
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 5


def window(t: float, start: float, dur: float, fade_in: float = 0.2,
           fade_out: float = 0.2) -> float:
    """A 0..1 envelope over [start, start+dur] with smooth edges (in seconds)."""
    if t < start or t > start + dur:
        return 0.0
    u = (t - start) / max(1e-6, dur)
    a = clamp01(u / max(1e-6, fade_in)) if fade_in > 0 else 1.0
    b = clamp01((1.0 - u) / max(1e-6, fade_out)) if fade_out > 0 else 1.0
    return ease_in_out_cubic(min(a, b))


# --- deterministic pseudo-random ---------------------------------------------

def hash01(*ints: int) -> float:
    """A stable pseudo-random float in [0, 1) from integers (splitmix-style)."""
    h = 0x9E3779B97F4A7C15
    for v in ints:
        h ^= (int(v) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        h = (h ^ (h >> 30)) * 0x94D049BB133111EB & 0xFFFFFFFFFFFFFFFF
        h ^= h >> 31
    return (h & 0xFFFFFFFF) / 0x100000000


def hash_vec(n: int, *ints: int) -> np.ndarray:
    """n stable pseudo-random floats in [0, 1) derived from ``ints``."""
    out = np.empty(n, dtype=np.float32)
    h = 0x9E3779B97F4A7C15
    for v in ints:
        h ^= (int(v) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        h = (h ^ (h >> 30)) * 0x94D049BB133111EB & 0xFFFFFFFFFFFFFFFF
        h ^= h >> 31
    state = h
    for i in range(n):
        state = (state * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        out[i] = ((state >> 33) & 0xFFFFFFFF) / 0x100000000
    return out


# --- beat timing --------------------------------------------------------------

def beat_of(frame: int) -> int:
    return min(N_BEATS - 1, frame // BEAT_LEN)


def local_t(frame: int) -> float:
    """Seconds into the current beat."""
    return (frame % BEAT_LEN) / 30.0


def t_of(frame: int) -> float:
    return frame / 30.0


def beat_start(beat: int) -> int:
    return beat * BEAT_LEN


def pulse(t: float, bpm: float = 100.0, sharpness: float = 6.0) -> float:
    """A decaying pulse locked to a tempo, for kick-synced accents."""
    period = 60.0 / bpm
    phase = (t % period) / period
    return math.exp(-phase * sharpness)
