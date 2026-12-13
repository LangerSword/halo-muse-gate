"""The 12-beat timeline for the recovery film.

Each beat is ~3.33 s = 100 frames. ``TITLES`` and ``KICKERS`` are the type
content; ``scene_for`` in film.py maps a beat index to its renderer.
"""
from __future__ import annotations

from .palette import BEAT_LEN, N_BEATS

# beat index -> (kicker, main line, mono line)
BEATS = [
    ("TRAINING DATA", "42 episodes", "42 / 42"),
    ("EPISODE 01", "the first fault stops it", "STOP"),
    ("BASELINE", "0 recovered", "0 / 42"),
    ("THE FIX BEGINS", "force the failure", "RAISE"),
    ("TOOL CALL", "refused write", "EACCES"),
    ("TRACE", "read the error", "READ"),
    ("RECOVERY", "retry", "RETRY"),
    ("ADAPTER ONLINE", "doors light one by one", "01 -> 42"),
    ("PROGRESS", "32 of 42", "32 / 42"),
    ("BENCHMARK", "QuixBugs 10/28", "10 / 28"),
    ("HONESTY", "the honest wash", "0 / 2  vs  0 / 2"),
    ("HALO-MUSE-GATE", "halo-muse-gate", "github.com/LangerSword/halo-muse-gate"),
]

assert len(BEATS) == N_BEATS


def beat_span(beat: int) -> tuple[int, int]:
    """[start, end) frame numbers of a beat."""
    return beat * BEAT_LEN, (beat + 1) * BEAT_LEN


def beat_progress(frame: int) -> tuple[int, float]:
    """(beat index, 0..1 progress within the beat)."""
    b = min(N_BEATS - 1, frame // BEAT_LEN)
    return b, (frame % BEAT_LEN) / BEAT_LEN
