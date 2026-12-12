#!/usr/bin/env python3
"""Synthesize the 45-second score for the "42 doors" film (lane D).

100 BPM, A minor, 48 kHz stereo. Sections are keyed to the beat table in
`film/SCRIPT.md`, not looped:

    0-9s    quiet: low drone + heartbeat thump, flatline, silence/reverse swell
    9-19s   kick enters on the beat grid (100 BPM from 9s), hats offbeat
    19-23s  arpeggio plucks in 8ths join
    23-31s  full groove (drums double, hats 8ths), hard stop at 31s
    31-35s  sparse pluck only (the door grid counting in)
    35-41s  drone only (the honest paper cards)
    41-45s  final A-minor chord

Writes `film/out/score.wav` via the stdlib `wave` module, prints per-section
RMS in dBFS, and asserts the quietest-to-loudest spread is at least 5 dB.

Only numpy + the standard library. Deterministic (fixed RNG seed).
"""

import math
import sys
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:
    # A bare system python3 has no numpy; this repo's .venv does. Fall back
    # to it so `python3 film/score.py` works from a clean shell too.
    venv_lib = Path(__file__).resolve().parent.parent / ".venv" / "lib"
    for site_packages in sorted(venv_lib.glob("python*/site-packages")):
        sys.path.insert(0, str(site_packages))
    import numpy as np

SR = 48_000
DURATION = 45.0
BPM = 100.0
BEAT = 60.0 / BPM          # 0.6 s
EIGHTH = BEAT / 2.0        # 0.3 s
GRID0 = 9.0                # beat grid anchors at the 9s restart (beat 4)
N = int(round(DURATION * SR))

A1 = 55.0
NOTE = {  # A minor, equal temperament from A4 = 440
    "A2": 110.0, "B2": 123.47, "C3": 130.81, "D3": 146.83, "E3": 164.81,
    "F3": 174.61, "G3": 196.0, "A3": 220.0, "B3": 246.94, "C4": 261.63,
    "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.0, "A4": 440.0,
    "C5": 523.25, "E5": 659.25,
}

# (name, start_s, end_s) -- the dynamics the beat table prescribes.
SECTIONS = [
    ("quiet 0-9s (drone/heartbeat)", 0.0, 9.0),
    ("kick build 9-19s", 9.0, 19.0),
    ("arpeggio 19-23s", 19.0, 23.0),
    ("full 23-31s", 23.0, 31.0),
    ("sparse pluck 31-35s", 31.0, 35.0),
    ("drone only 35-41s", 35.0, 41.0),
    ("final chord 41-45s", 41.0, 45.0),
]

rng = np.random.default_rng(42)
mix = np.zeros((N, 2), dtype=np.float64)


def idx(t_s: float) -> int:
    return int(round(t_s * SR))


def add(mono: np.ndarray, start_s: float, gain: float = 1.0,
        pan: float = 0.0, not_after_s: float | None = None) -> None:
    """Add a mono signal at `start_s`, constant-power panned."""
    s = idx(start_s)
    if s >= N:
        return
    e = min(N, s + len(mono))
    if not_after_s is not None:
        e = min(e, idx(not_after_s))
    if e <= s:
        return
    g_l = gain * math.cos((pan + 1.0) * math.pi / 4.0)
    g_r = gain * math.sin((pan + 1.0) * math.pi / 4.0)
    mix[s:e, 0] += mono[: e - s] * g_l
    mix[s:e, 1] += mono[: e - s] * g_r


def add_stereo(stereo: np.ndarray, start_s: float, gain: float = 1.0,
               not_after_s: float | None = None) -> None:
    s = idx(start_s)
    if s >= N:
        return
    e = min(N, s + len(stereo))
    if not_after_s is not None:
        e = min(e, idx(not_after_s))
    if e <= s:
        return
    mix[s:e] += stereo[: e - s] * gain


def fft_filter(x: np.ndarray, gain_fn) -> np.ndarray:
    """Zero-phase spectral filter, normalised back to unit RMS."""
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    out = np.fft.irfft(spec * gain_fn(freqs), n=len(x))
    rms = np.sqrt(np.mean(out ** 2))
    return out / rms if rms > 0 else out


def smooth_env(length: int, attack_s: float, release_s: float) -> np.ndarray:
    """1 -> (attack ramp up) -> sustain -> (release ramp down)."""
    env = np.ones(length)
    a, r = idx(attack_s), idx(release_s)
    if a > 0:
        env[:a] *= np.linspace(0.0, 1.0, a)
    if r > 0:
        env[-r:] *= np.linspace(1.0, 0.0, r)
    return env


# --------------------------------------------------------------------------
# Noise beds (generated once, sliced per section so they stay continuous)
# --------------------------------------------------------------------------
def _noise_stereo(gain_fn) -> np.ndarray:
    return np.column_stack([
        fft_filter(rng.standard_normal(N), gain_fn),
        fft_filter(rng.standard_normal(N), gain_fn),
    ])


# Drone noise: heavily low-passed ("filtered noise" under the detuned sines).
drone_noise = _noise_stereo(lambda f: 1.0 / (1.0 + (f / 400.0) ** 2))
# Shimmer noise: broad band around ~3 kHz, swept by envelope per section.
shimmer_noise = _noise_stereo(
    lambda f: 1.0 / (1.0 + ((np.maximum(f, 1.0) - 3000.0) / 1800.0) ** 2))


def add_drone(start_s: float, end_s: float, amp: float) -> None:
    """Two detuned A1 sines (stereo detune) + a quiet A2 + filtered noise."""
    s, e = idx(start_s), idx(end_s)
    if e <= s:
        return
    t = np.arange(s, e) / SR  # absolute time: phase survives section cuts
    seg_len = e - s
    env = smooth_env(seg_len, 0.3, 0.4)
    cents = 2.0 ** (4.0 / 1200.0)  # ~4 cents detune between the pair
    left = (np.sin(2 * np.pi * A1 * t)
            + 0.6 * np.sin(2 * np.pi * A1 * cents * t)
            + 0.35 * np.sin(2 * np.pi * 2 * A1 * t))
    right = (np.sin(2 * np.pi * A1 * cents * t)
             + 0.6 * np.sin(2 * np.pi * A1 * t)
             + 0.35 * np.sin(2 * np.pi * 2 * A1 * t))
    drone = np.column_stack([left, right]) * (0.055 * amp)
    drone += drone_noise[s:e] * (0.02 * amp)
    add_stereo(drone * env[:, None], start_s)


# --------------------------------------------------------------------------
# One-shot instruments
# --------------------------------------------------------------------------
def heartbeat(amp: float) -> np.ndarray:
    """60 Hz sine thump, fast decay (plus a soft second lub)."""
    t = np.arange(idx(0.5)) / SR
    sig = np.sin(2 * np.pi * 60.0 * t) * np.exp(-11.0 * t)
    t2 = t + 0.18
    sig += 0.55 * np.sin(2 * np.pi * 60.0 * t2) * np.exp(-11.0 * t2) * (t >= 0.18)
    return sig * amp


def kick(amp: float) -> np.ndarray:
    """Sine sweep 120 -> 45 Hz with a decaying amplitude envelope."""
    t = np.arange(idx(0.16)) / SR
    freq = 45.0 + 75.0 * np.exp(-28.0 * t)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = (1.0 - np.exp(-300.0 * t)) * np.exp(-16.0 * t)
    return np.sin(phase) * env * amp


def hat(amp: float, dur_s: float = 0.055) -> np.ndarray:
    """Short high-passed noise burst (noise minus its smoothed self)."""
    n = idx(dur_s)
    noise = rng.standard_normal(n)
    k = 24
    smooth = np.convolve(noise, np.ones(k) / k, mode="same")
    hp = noise - smooth
    t = np.arange(n) / SR
    return hp * np.exp(-90.0 * t) * amp * 0.55


def pluck(freq: float, amp: float, dur_s: float = 0.45,
          decay: float = 7.0) -> np.ndarray:
    """Decaying triangle wave at `freq`."""
    t = np.arange(idx(dur_s)) / SR
    phase = (freq * t) % 1.0
    tri = 1.0 - 4.0 * np.abs(np.round(phase - 0.25) - (phase - 0.25))
    return tri * np.exp(-decay * t) * amp


def add_shimmer(start_s: float, end_s: float, amp: float,
                shape: str = "swell") -> None:
    """Slow noise sweep: a long raised swell of the band-passed noise."""
    s, e = idx(start_s), idx(end_s)
    seg = shimmer_noise[s:e]
    u = np.linspace(0.0, 1.0, e - s)
    if shape == "swell":       # rises, peaks mid-section, falls (thread)
        env = np.sin(np.pi * u) ** 1.5
    elif shape == "reverse":   # reverse-swell into the 9s restart
        env = u ** 3
    else:                      # held faint underlay
        env = smooth_env(e - s, 0.5, 0.5)
    add_stereo(seg * (env * amp)[:, None], start_s)


# --------------------------------------------------------------------------
# Build the arrangement
# --------------------------------------------------------------------------
def build() -> np.ndarray:
    # -- Act 1, 0-9s: quiet -------------------------------------------------
    add_drone(0.0, 6.0, amp=1.0)
    # One thump in beat 1, then the flatline pattern in beats 2 (3-6s):
    # same pulse, weakening, then nothing after ~6s.
    for t_s, a in [(0.7, 0.85), (3.3, 0.75), (4.25, 0.58), (5.2, 0.42), (5.95, 0.28)]:
        add(heartbeat(a), t_s, gain=0.9)
    # Beat 3 (6-9s): near-silence, one reverse swell into the restart.
    add_shimmer(6.0, 9.0, amp=0.10, shape="reverse")
    swell_t = np.arange(idx(9.0) - idx(6.0)) / SR
    u = swell_t / 3.0
    add(np.sin(2 * np.pi * np.linspace(220.0, 440.0, len(swell_t)) * swell_t)
        * (u ** 3) * 0.03, 6.0)

    # -- Act 2, 9-19s: kick enters on the 100 BPM grid ----------------------
    add_drone(9.0, 31.0, amp=1.15)
    t_s = GRID0
    while t_s < 19.0:
        add(kick(0.72), t_s)
        add(hat(0.30), t_s + EIGHTH, pan=0.25)   # offbeat hats
        t_s += BEAT
    # Beat 5 (12-15s): a woodblock tick per refused door.
    for t_s in (12.6, 13.5, 14.4):
        add(pluck(880.0, 0.16, dur_s=0.14, decay=30.0), t_s, pan=-0.2)
    # Beat 6 (15-19s): thread shimmer as the orb writes the patch.
    add_shimmer(15.0, 19.0, amp=0.055, shape="swell")

    # -- Act 3, 19-31s: arpeggio, then full groove --------------------------
    chords = [  # Am - F - C - G, one chord per 8 eighths (4.8s per pair)
        ["A3", "C4", "E4", "A4", "E4", "C4", "A3", "C4"],
        ["F3", "A3", "C4", "F4", "C4", "A3", "F3", "A3"],
        ["C4", "E4", "G4", "C5", "G4", "E4", "C4", "E4"],
        ["G3", "B3", "D4", "G4", "D4", "B3", "G3", "B3"],
    ]
    step = 0
    arp_t = GRID0 + 34 * EIGHTH  # 19.2s: first 8th on-grid at/after 19s
    while arp_t < 31.0:
        chord = chords[(step // 8) % len(chords)]
        freq = NOTE[chord[step % 8]]
        full = arp_t >= 23.0
        gain = 0.30 if full else 0.22
        pan = -0.35 + 0.35 * ((step % 4) / 1.5)
        add(pluck(freq, gain), arp_t, pan=pan, not_after_s=31.0)
        if full:  # octave shimmer-pluck doubles the line in the full section
            add(pluck(freq * 2, gain * 0.35), arp_t, pan=pan, not_after_s=31.0)
        arp_t += EIGHTH
        step += 1

    # Drums: steady quarters 19-23, doubled from 23s, full to the 31s stop.
    t_s = GRID0 + 17 * BEAT  # 19.2s
    while t_s < 23.0:
        add(kick(0.78), t_s)
        add(hat(0.34), t_s, pan=-0.2)
        add(hat(0.34), t_s + EIGHTH, pan=0.2)
        t_s += BEAT
    t_s = GRID0 + 24 * BEAT  # 23.4s, first beat-grid point inside 23-31s
    while t_s < 31.0:
        add(kick(0.88), t_s)
        add(kick(0.45), t_s + EIGHTH, not_after_s=31.0)  # drums double
        add(hat(0.48), t_s, pan=-0.25)
        add(hat(0.48, dur_s=0.09), t_s + EIGHTH, pan=0.25)
        t_s += BEAT
    add(kick(0.88), 9.0 + 17 * BEAT - BEAT)  # keep the 18.6 beat present
    add_shimmer(23.0, 31.0, amp=0.03, shape="held")

    # -- Beat 10, 31-35s: hard stop, then sparse pluck per square -----------
    # (Everything above is truncated at 31.0s: the full groove hard-cuts.)
    scale = ["A3", "C4", "E4", "G4", "A4", "G4", "E4", "C4",
             "A3", "C4", "E4", "G4", "A4", "E4"]
    for i, name in enumerate(scale):
        add(pluck(NOTE[name], 0.20, dur_s=0.5, decay=5.0),
            31.2 + i * 0.28, pan=-0.3 + 0.15 * (i % 5), not_after_s=35.0)

    # -- Beats 11-12, 35-41s: drone only -------------------------------------
    add_drone(35.0, 41.0, amp=0.9)

    # -- Beat 13, 41-45s: final A-minor chord, resolve -----------------------
    s, e = idx(41.0), N
    t = np.arange(e - s) / SR
    env = smooth_env(e - s, 0.45, 0.7)
    env *= np.exp(-0.06 * t)  # gentle settle, no loop feel
    chord = np.zeros((e - s, 2))
    pans = [-0.5, -0.25, 0.0, 0.25, 0.5, 0.1]
    for j, name in enumerate(["A2", "E3", "A3", "C4", "E4", "A4"]):
        f = NOTE[name]
        tone = (np.sin(2 * np.pi * f * t)
                + 0.30 * np.sin(2 * np.pi * 2 * f * t)
                + 0.08 * np.sin(2 * np.pi * 3 * f * t))
        pan = pans[j]
        chord[:, 0] += tone * 0.11 * math.cos((pan + 1) * math.pi / 4)
        chord[:, 1] += tone * 0.11 * math.sin((pan + 1) * math.pi / 4)
    add_stereo(chord * env[:, None], 41.0)
    add_shimmer(41.0, 45.0, amp=0.015, shape="held")

    # Micro fade at the very head so sample zero is not a click.
    head = idx(0.02)
    mix[:head] *= np.linspace(0.0, 1.0, head)[:, None]
    return mix


def main() -> int:
    audio = build()

    # Leave headroom without touching the dynamics ratios.
    peak = float(np.max(np.abs(audio)))
    if peak > 0.89:
        audio *= 0.89 / peak

    out_path = Path(__file__).resolve().parent / "out" / "score.wav"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.round(np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    print(f"wrote {out_path}  ({DURATION:.0f}s, {SR} Hz, stereo, 16-bit)")
    print(f"{'section':34s} {'RMS':>10s} {'dBFS':>9s}")
    db_by_section = []
    for name, a, b in SECTIONS:
        seg = audio[idx(a):idx(b)]
        rms = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
        db = 20.0 * math.log10(rms) if rms > 0 else float("-inf")
        db_by_section.append(db)
        print(f"{name:34s} {rms:10.5f} {db:9.2f}")

    spread_db = max(db_by_section) - min(db_by_section)
    print(f"RMS spread quietest->loudest: {spread_db:.2f} dB (required >= 5.00 dB)")
    assert spread_db >= 5.0, (
        f"RMS spread {spread_db:.2f} dB is below the required 5 dB")
    print("PASS: RMS spread >= 5 dB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
