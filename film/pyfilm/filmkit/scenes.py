"""The twelve scenes of the recovery film.

Each ``scene_*`` function draws one beat of a frame: background atmosphere,
a motion-graphics element driven by the beat's progress, and kinetic type.
All of them are pure functions of (frame_no, t, ctx).

Layout grid: left margin 150; kicker y 246; headline block y 360-660;
mono line y 772; rule y 830.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import backdrop, gfx
from .gfx import record as gfx_record
from .motion import (clamp01, ease_in_cubic, ease_in_out_cubic, ease_out_back,
                     ease_out_cubic, ease_out_expo, ease_out_quint, hash01,
                     hash_vec, pulse)
from .palette import (ACCENT, BEAT_LEN, ERROR, FPS, H, INK, MUTED, PAPER,
                      SUCCESS, W, WHITE, font)

MARGIN = 150
KICKER_Y = 246
HEAD_Y = 360
MONO_Y = 772
RULE_Y = 830
RULE_X1 = W - MARGIN


@dataclass
class Ctx:
    """Per-run state shared by every scene."""
    score: object                 # filmkit.score.Score
    env: np.ndarray               # per-frame loudness 0..1
    paper_soft: np.ndarray        # 8x4 gradient fields, see film.py
    ink_soft: np.ndarray

    def level(self, frame_no: int) -> float:
        return float(self.env[min(len(self.env) - 1, frame_no)])


# --- shared type helpers -------------------------------------------------------

def kicker_and_rule(frame: np.ndarray, text: str, p: float, rgb=MUTED,
                    rule_colour=None) -> None:
    """Small tracked-out label plus a rule that draws in from the left."""
    if not text:
        return
    a = ease_out_cubic(p / 0.25) if p < 0.25 else 1.0
    x = MARGIN - 24 * (1 - a)
    gfx.draw_text(frame, text, x, KICKER_Y, "mono", 26, rgb,
                  tracking=9, alpha=0.85 * a)
    rule_w = (RULE_X1 - MARGIN) * ease_out_quint(clamp01((p - 0.05) / 0.45))
    if rule_w > 2:
        col = rule_colour or rgb
        y = RULE_Y
        frame[y:y + 1, MARGIN:MARGIN + int(rule_w)] = np.asarray(col, np.float32) * 0.55


def mono_line(frame: np.ndarray, text: str, p: float, rgb=MUTED,
              size: int = 30, y: int = MONO_Y, typing: bool = True) -> None:
    """A mono line that types itself on, with a block cursor while typing."""
    if not text:
        return
    if typing:
        n = int(len(text) * ease_out_cubic(clamp01(p / 0.5)))
        shown = text[:n]
        cursor = (p / 0.5) < 1.0
    else:
        shown, cursor = text, False
    if not shown:
        return
    x = MARGIN
    bb = gfx.draw_text(frame, shown, x, y, "mono", size, rgb, alpha=0.9)
    if cursor:
        cx = bb[2] + 6
        frame[y:y + size, cx:cx + int(size * 0.55)] = np.asarray(rgb, np.float32) * 0.8


def headline(frame: np.ndarray, text: str, p: float, size: int = 172,
             rgb=PAPER, y: int = HEAD_Y, x: int = MARGIN, tracking: float = -2.0,
             delay: float = 0.0, anchor: str = "left", mask: bool = True,
             drift: float = 0.0) -> tuple[int, int, int, int]:
    """Display type that slides in from the right behind a moving mask.

    ``p`` is beat progress; ``delay`` offsets the entrance. The mask reveals the
    line left-to-right with an eased edge, and the line settles from a slight
    overshoot offset. Returns the ink bbox.
    """
    q = clamp01((p - delay) / 0.42)
    if q <= 0.0:
        return (0, 0, 0, 0)
    e = ease_out_expo(q)
    dx = (1 - e) * 90 + drift
    alpha = clamp01(q * 2.6)
    mask_img, bbox = gfx.text_layer(text, "display", size, tracking)
    if bbox[2] <= bbox[0]:
        return (0, 0, 0, 0)
    bx0, by0, bx1, by1 = bbox
    sub = mask_img[by0:by1, bx0:bx1]
    ink_w = bx1 - bx0
    if mask:
        ink_w_local = ink_w
        soft = max(24.0, ink_w_local * 0.18)
        front = -soft + e * (ink_w_local + soft)
        xs = np.arange(ink_w_local, dtype=np.float32)
        wipe = np.clip((front - xs) / soft + 1.0, 0.0, 1.0)[None, :]
        sub = sub * wipe
    ox = int(round(x - (ink_w / 2 if anchor == "center" else 0) - bx0 + dx))
    oy = int(round(y - by0))
    gfx_record(text, "display", size, tracking, ox, oy, (bx0, by0, bx1, by1), rgb, alpha)
    gfx._blit_alpha(frame, sub, ox, oy, rgb, alpha)
    return (ox + bx0, oy + by0, ox + bx0 + ink_w, oy + by0 + (by1 - by0))


def big_number(frame: np.ndarray, text: str, cx: float, cy: float, size: int,
               rgb, p: float, delay: float = 0.0, scale_from: float = 1.14) -> None:
    """A hero number that settles from oversize, with a soft glow behind it."""
    q = clamp01((p - delay) / 0.4)
    if q <= 0.0:
        return
    e = ease_out_expo(q)
    s = int(size * (1 + (scale_from - 1) * (1 - e)))
    alpha = clamp01(q * 3)
    mask, bbox = gfx.text_layer(text, "display", s, -s * 0.03)
    if bbox[2] <= bbox[0]:
        return
    bx0, by0, bx1, by1 = bbox
    sub = mask[by0:by1, bx0:bx1]
    ink_w, ink_h = bx1 - bx0, by1 - by0
    ox = int(cx - ink_w / 2 - bx0)
    oy = int(cy - ink_h / 2 - by0)
    glow = gfx.glow(sub, 48, downscale=4)
    gfx._blit_alpha(frame, glow, ox, oy, rgb, alpha * 0.55)
    gfx_record(text, "hero", s, -s * 0.03, ox, oy, (bx0, by0, bx1, by1), rgb, alpha)
    gfx._blit_alpha(frame, sub, ox, oy, rgb, alpha)


def atmosphere(frame_no: int, t: float, scroll_speed: float = 0.35,
               horizon: float = 470.0, grid_alpha: float = 0.14,
               particle_count: int = 240, glow_rgb=ACCENT, glow_strength: float = 0.10,
               level: float = 0.5) -> np.ndarray:
    """The common moving background: gradient, perspective grid, particles, glow."""
    frame = backdrop.radial_bg(W * 0.5, H * 0.36 + 40 * np.sin(t * 0.2), 980,
                               (26, 27, 33), INK, falloff=2.4)
    grid = backdrop.perspective_grid(t, horizon_y=horizon, scroll=t * scroll_speed,
                                     alpha=grid_alpha)
    gfx.mix(frame, np.broadcast_to(np.asarray(MUTED, np.float32), (H, W, 3)), grid)
    del grid
    part = backdrop.particles(t, frame_no, particle_count)
    gfx.mix(frame, np.broadcast_to(np.asarray(PAPER, np.float32), (H, W, 3)), part)
    del part
    # a breathing glow that follows the music
    g = gfx.radial_glow(W * 0.5, H * 0.42, 420 + 60 * level,
                       (0, 0, 0), glow_strength * (0.5 + level), 2.0)
    gfx.mix_add(frame, np.broadcast_to(np.asarray(glow_rgb, np.float32), (H, W, 3)), g)
    del g
    # a left-side scrim so the type column always reads over the moving ground
    xs = np.arange(W, dtype=np.float32)
    scrim = np.clip(1.0 - xs / 1400.0, 0.0, 1.0) ** 1.4 * 0.24
    frame *= (1.0 - scrim)[None, :, None]
    return frame


def waveform(frame: np.ndarray, ctx: Ctx, t: float, rgb, y: float = 930,
             amp: float = 70, alpha: float = 0.55, width: float = 1500) -> None:
    layer = backdrop.waveform_band(ctx.score, t, n_points=420, span=1.6,
                                   cx=W / 2, cy=y, width=width, amp=amp,
                                   rgb=rgb, alpha=alpha)
    gfx.mix_add(frame, layer, 1.0)


def paper_card(frame_no: int, t: float, ctx: Ctx, with_grid: bool = False) -> np.ndarray:
    """A warm paper ground with a faint dot field and grain-friendly texture."""
    frame = ctx.paper_soft.copy()
    if with_grid:
        grid = backdrop.perspective_grid(t, horizon_y=300, scroll=t * 0.18,
                                         alpha=0.05)
        gfx.mix(frame, np.broadcast_to(np.asarray(INK, np.float32), (H, W, 3)), grid)
    return frame


# --- 01: 42 episodes ------------------------------------------------------------

def scene_42(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.3, grid_alpha=0.13,
                       glow_rgb=ACCENT, glow_strength=0.08, level=ctx.level(frame_no))
    cols, rows = 7, 6
    cell, gap = 54, 26
    gw = cols * cell + (cols - 1) * gap
    x0 = W - MARGIN - gw
    y0 = 258
    # each cell pops in, staggered, and one row of cells carries a travelling highlight
    for i in range(42):
        c, r = i % cols, i // cols
        q = clamp01((p - 0.02 - i * 0.006) / 0.3)
        if q <= 0:
            continue
        e = ease_out_back(q, 1.4)
        s = cell * e
        x = x0 + c * (cell + gap) + (cell - s) / 2
        y = y0 + r * (cell + gap) + (cell - s) / 2
        hot = clamp01(1.0 - abs(((i / 42) - (p * 0.9)) * 9))
        col = np.asarray(ACCENT, np.float32) * (0.22 + 0.78 * hot)
        gfx.rounded_rect_blit(frame, x, y, x + s, y + s, 8, col, 0.9)
    kicker_and_rule(frame, "TRAINING DATA", p)
    headline(frame, "42 episodes", p, size=196)
    mono_line(frame, "42 / 42 collected", p)
    waveform(frame, ctx, t, ACCENT, y=915, amp=52, alpha=0.4)
    return frame


# --- 02: the first fault stops it --------------------------------------------------

def scene_first_fault(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.42, grid_alpha=0.16,
                       glow_rgb=ERROR, glow_strength=0.06, level=ctx.level(frame_no))
    horizon = 430
    cx = W * 0.5
    # a corridor of door frames; door 0 is the fault, everything past it stays dark
    fault_t = 0.30
    faulty = p > fault_t
    for i in range(24):
        z = 1.0 + i * 0.62
        depth = 1.0 / z
        hgt = 620 * depth
        wid = 250 * depth
        y = horizon + 120 * depth
        alpha = 0.05 + 0.30 * depth
        for side in (-1, 1):
            x = cx + side * (170 + 520 * depth)
            m = gfx.rounded_rect_mask(x - wid / 2, y - hgt / 2, x + wid / 2,
                                      y + hgt / 2, max(2, 6 * depth))
            if i == 0 and faulty:
                flash = clamp01((p - fault_t) / 0.08)
                jitter = 6 * (1 - clamp01((p - fault_t) / 0.3)) * hash01(frame_no, i)
                col = np.asarray(ERROR, np.float32)
                gfx.mix(frame, np.broadcast_to(col, (H, W, 3)),
                        m * (0.55 + 0.4 * flash) * (1 - jitter / 24))
            else:
                col = np.asarray(MUTED, np.float32)
                dim = 0.25 if faulty else 1.0
                gfx.mix(frame, np.broadcast_to(col, (H, W, 3)), m * alpha * dim)
    # the stop: an error ring slams around the fault door and the frame dims
    if faulty:
        q = clamp01((p - fault_t) / 0.35)
        if q > 0:
            r = 90 + 260 * ease_out_expo(q)
            ring = gfx.arc_mask(cx, horizon + 120, r, -90, 270, 3)
            gfx.mix(frame, np.broadcast_to(np.asarray(ERROR, np.float32), (H, W, 3)),
                    ring * (1 - q) * 0.8)
            dim = 0.45 * ease_out_cubic(q)
            frame *= (1 - dim)
    kicker_and_rule(frame, "EPISODE 01", p, rule_colour=ERROR)
    headline(frame, "the first fault", p, size=180, delay=0.02)
    headline(frame, "stops it", p, size=180, y=HEAD_Y + 170, delay=0.1, rgb=ERROR)
    mono_line(frame, "STOP AT 01", p)
    return frame


# --- 03: 0 recovered --------------------------------------------------------------

def scene_zero(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.12, grid_alpha=0.09,
                       particle_count=160, glow_rgb=ERROR, glow_strength=0.05,
                       level=ctx.level(frame_no))
    # the giant zero, with a ring that fails to close
    big_number(frame, "0", W / 2, H * 0.46, 520, ERROR, p, scale_from=1.2)
    q = clamp01((p - 0.12) / 0.6)
    if q > 0:
        r = 260
        ring = gfx.arc_mask(W / 2, H * 0.46, r, -90, -90 + 330 * ease_in_out_cubic(q), 2)
        gfx.mix(frame, np.broadcast_to(np.asarray(ERROR, np.float32), (H, W, 3)), ring * 0.5)
    # flatline
    flat_y = 908
    w = ease_out_quint(clamp01(p / 0.5)) * 1300
    x0 = W / 2 - w / 2
    frame[flat_y:flat_y + 2, int(x0):int(x0 + w)] = np.asarray(ERROR, np.float32) * 0.8
    kicker_and_rule(frame, "BASELINE", p, rule_colour=ERROR)
    mono_line(frame, "0 / 42 recovered", p)
    return frame


# --- 04: force the failure -----------------------------------------------------------

def scene_force(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = paper_card(frame_no, t, ctx, with_grid=True)
    # an accent block sweeps in behind the type
    q = clamp01((p - 0.02) / 0.35)
    if q > 0:
        e = ease_out_expo(q)
        bw = 1060 * e
        m = gfx.rounded_rect_mask(MARGIN - 30, HEAD_Y - 26, MARGIN - 30 + bw,
                                  HEAD_Y + 350, 10)
        gfx.mix(frame, np.broadcast_to(np.asarray(ACCENT, np.float32), (H, W, 3)), m * 0.92)
    kicker_and_rule(frame, "THE FIX BEGINS", p, rgb=INK, rule_colour=INK)
    headline(frame, "force the", p, size=200, rgb=PAPER, delay=0.08)
    headline(frame, "failure", p, size=200, y=HEAD_Y + 190, rgb=INK, delay=0.16)
    mono_line(frame, "RAISE THE FAULT ON PURPOSE", p, rgb=INK)
    # a signal that gets slammed flat by a falling weight bar
    base_y = 940
    xs = np.arange(int(MARGIN), int(RULE_X1))
    u = (xs - MARGIN) / (RULE_X1 - MARGIN)
    amp = 26 * (1 - ease_in_cubic(clamp01((p - 0.55) / 0.25)))
    ys = base_y + np.sin(u * 46 + t * 9) * amp
    for x, y in zip(xs, ys):
        yi = int(y)
        frame[yi:yi + 2, x] = np.asarray(INK, np.float32) * 0.8
    if p > 0.55:
        q2 = clamp01((p - 0.55) / 0.2)
        bar_y = int(700 + 240 * ease_in_cubic(q2))
        frame[bar_y:bar_y + 6, MARGIN:RULE_X1] = np.asarray(ACCENT, np.float32)
    return frame


# --- 05: refused write ---------------------------------------------------------------

def scene_refused(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.3, grid_alpha=0.12,
                       glow_rgb=ERROR, glow_strength=0.07, level=ctx.level(frame_no))
    # a tool-call card that gets stamped
    cw, chh = 680, 200
    cx, cy = W - MARGIN - cw / 2, H * 0.60
    q = clamp01(p / 0.25)
    rise = (1 - ease_out_back(q, 1.2)) * 60
    x0, y0 = cx - cw / 2, cy - chh / 2 + rise
    shake = 0.0
    if p > 0.38:
        shake = (1 - clamp01((p - 0.38) / 0.25)) * 14 * hash01(frame_no, 3)
    x0 += shake * np.sin(frame_no * 2.7)
    m = gfx.rounded_rect_mask(x0, y0, x0 + cw, y0 + chh, 16)
    gfx.mix(frame, np.broadcast_to(np.asarray((22, 23, 28), np.float32), (H, W, 3)), m)
    border = gfx.rounded_rect_mask(x0, y0, x0 + cw, y0 + chh, 16) - \
        gfx.rounded_rect_mask(x0 + 3, y0 + 3, x0 + cw - 3, y0 + chh - 3, 14)
    gfx.mix(frame, np.broadcast_to(np.asarray(ERROR, np.float32), (H, W, 3)),
            np.clip(border, 0, 1) * 0.65)
    gfx.draw_text(frame, "tool_call  write_file(", x0 + 30, y0 + 34, "mono", 28, MUTED,
                  alpha=0.9 * q)
    gfx.draw_text(frame, '  "recovery_patch.diff"', x0 + 30, y0 + 78, "mono", 28,
                  PAPER, alpha=0.85 * q)
    gfx.draw_text(frame, ")", x0 + 30, y0 + 122, "mono", 28, MUTED, alpha=0.9 * q)
    # the stamp
    if p > 0.38:
        qs = clamp01((p - 0.38) / 0.28)
        s = 1.6 - 0.6 * ease_out_back(qs, 2.0)
        stamp = "EACCES"
        sm, sb = gfx.text_layer(stamp, "display", int(96 * s), -2)
        if sb[2] > sb[0]:
            sub = sm[sb[1]:sb[3], sb[0]:sb[2]]
            gfx._blit_alpha(frame, sub, int(cx - (sb[2] - sb[0]) / 2),
                           int(cy - 10 - (sb[3] - sb[1]) / 2), ERROR, qs)
        ring_r = 70 * s
        ring = gfx.arc_mask(cx, cy - 10, ring_r, 0, 360, 4)
        gfx.mix(frame, np.broadcast_to(np.asarray(ERROR, np.float32), (H, W, 3)),
                ring * qs * 0.7)
    kicker_and_rule(frame, "TOOL CALL", p, rule_colour=ERROR)
    headline(frame, "refused write", p, size=180, delay=0.05)
    mono_line(frame, "EACCES: permission denied", p, rgb=ERROR)
    return frame


# --- 06: read the error ---------------------------------------------------------------

TRACE_LINES = [
    ("Traceback (most recent call last):", MUTED),
    ('  File "agent/tools.py", line 214, in write_file', MUTED),
    ("    return sandbox.write(path, data)", MUTED),
    ("PermissionError: [Errno 13] Permission denied", ERROR),
    ('  -> "/workspace/out/patch.diff" is read-only', ERROR),
    ("  reason: sandbox mounted ro, retry with remount", ACCENT),
]


def scene_read(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.24, grid_alpha=0.10,
                       particle_count=180, glow_rgb=ACCENT, glow_strength=0.06,
                       level=ctx.level(frame_no))
    # a soft scrim under the trace block: type never sits on a busy area bare
    frame = backdrop.scrim(frame, 640, 440, 760, 240, strength=0.65)
    # trace lines stream in, then a scan line sweeps and locks onto the error line
    y = 306
    n = len(TRACE_LINES)
    scan = 0.0
    if p > 0.42:
        scan = ease_in_out_cubic(clamp01((p - 0.42) / 0.3))
    for i, (line, col) in enumerate(TRACE_LINES):
        q = clamp01((p - 0.02 - i * 0.05) / 0.22)
        if q <= 0:
            continue
        a = ease_out_cubic(q)
        emphasis = 1.0
        if scan > 0 and i in (3, 4):
            emphasis = 1.0 + 0.5 * np.sin(min(1.0, scan) * np.pi)
        gfx.draw_text(frame, line, MARGIN + 20 - 30 * (1 - a), y + i * 46, "mono", 30,
                      col, alpha=a * min(1.0, emphasis))
    if p > 0.42:
        sy = 306 + 46 * len(TRACE_LINES) * scan
        frame[int(sy):int(sy) + 1, MARGIN:MARGIN + 980] = \
            np.asarray(ACCENT, np.float32) * (1.0 - clamp01((p - 0.72) / 0.1)) * 0.7
    # a magnifier ring lands on the error line
    if p > 0.72:
        q = clamp01((p - 0.72) / 0.2)
        r = 60 + 10 * ease_out_back(q)
        m = gfx.arc_mask(MARGIN + 640, 306 + 46 * 4 + 12, r, 0, 360 * ease_out_cubic(q), 3)
        gfx.mix(frame, np.broadcast_to(np.asarray(ACCENT, np.float32), (H, W, 3)), m * 0.85)
    kicker_and_rule(frame, "TRACE", p, rule_colour=ACCENT)
    mono_line(frame, "read the error, not the symptom", p, rgb=PAPER, y=MONO_Y + 10)
    waveform(frame, ctx, t, ACCENT, y=985, amp=46, alpha=0.35)
    return frame


# --- 07: retry -------------------------------------------------------------------------

def scene_retry(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.36, grid_alpha=0.12,
                       glow_rgb=SUCCESS, glow_strength=0.10, level=ctx.level(frame_no))
    # the error card flips into a success card
    flip = ease_in_out_cubic(clamp01((p - 0.22) / 0.26))
    cw, chh = 760, 230
    cx, cy = W / 2 + 140, H * 0.43
    sx = abs(np.cos(flip * np.pi))
    x0, y0 = cx - cw * sx / 2, cy - chh / 2
    col = ERROR if flip < 0.5 else SUCCESS
    if sx > 0.04:
        m = gfx.rounded_rect_mask(x0, y0, x0 + cw * sx, y0 + chh, 14)
        gfx.mix(frame, np.broadcast_to(np.asarray((20, 22, 26), np.float32), (H, W, 3)), m)
        border = gfx.rounded_rect_mask(x0, y0, x0 + cw * sx, y0 + chh, 14) - \
            gfx.rounded_rect_mask(x0 + 3, y0 + 3, x0 + cw * sx - 3, y0 + chh - 3, 11)
        gfx.mix(frame, np.broadcast_to(np.asarray(col, np.float32), (H, W, 3)),
                np.clip(border, 0, 1) * 0.8)
        label = "write  ->  EACCES" if flip < 0.5 else "write  ->  ok"
        gfx.draw_text(frame, label, x0 + 36, y0 + 84, "mono", 34, col, alpha=0.95)
    # the check stroke draws itself
    if p > 0.52:
        q = clamp01((p - 0.52) / 0.3)
        pts = [(cx - 40, cy + 20), (cx - 8, cy + 52), (cx + 56, cy - 46)]
        if q < 0.45:
            a, b = pts[0], pts[1]
            u = q / 0.45
            seg = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)]
            gfx.mix(frame, np.broadcast_to(np.asarray(SUCCESS, np.float32), (H, W, 3)),
                    gfx.line_mask([a, seg[0]], 6) * 0.9)
        else:
            u = (q - 0.45) / 0.55
            b, c = pts[1], pts[2]
            end = (b[0] + (c[0] - b[0]) * u, b[1] + (c[1] - b[1]) * u)
            gfx.mix(frame, np.broadcast_to(np.asarray(SUCCESS, np.float32), (H, W, 3)),
                    gfx.line_mask([pts[0], b, end], 6) * 0.9)
    kicker_and_rule(frame, "RECOVERY", p, rule_colour=SUCCESS)
    headline(frame, "retry", p, size=230, rgb=SUCCESS, delay=0.06, tracking=-4)
    mono_line(frame, "RETRY 01 -> OK", p, rgb=SUCCESS)
    waveform(frame, ctx, t, SUCCESS, y=930, amp=60, alpha=0.5)
    return frame


# --- 08: doors light one by one ---------------------------------------------------------

def scene_doors(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.6, horizon=420, grid_alpha=0.16,
                       glow_rgb=SUCCESS, glow_strength=0.08, level=ctx.level(frame_no))
    horizon = 430
    cx = W * 0.5
    lit = 0
    lit_mask = np.zeros((H, W), dtype=np.float32)
    for i in range(21):
        z = 1.0 + i * 0.7
        depth = 1.0 / z
        hgt = 600 * depth
        wid = 240 * depth
        y = horizon + 130 * depth
        # doors light in a wave; 2 per depth step
        light_at = 0.06 + i * 0.032
        q = clamp01((p - light_at) / 0.16)
        if q > 0:
            lit += 2 if q >= 1 else 1
        for side in (-1, 1):
            x = cx + side * (160 + 540 * depth)
            dx0, dx1 = x - wid / 2, x + wid / 2
            dy0, dy1 = y - hgt / 2, y + hgt / 2
            col = SUCCESS if q > 0 else MUTED
            if q > 0:
                # accumulate the lit door into the shared glow mask
                mx0, my0 = max(0, int(dx0)), max(0, int(dy0))
                mx1, my1 = min(W, int(dx1) + 1), min(H, int(dy1) + 1)
                if mx1 > mx0 and my1 > my0:
                    lit_mask[my0:my1, mx0:mx1] = np.maximum(
                        lit_mask[my0:my1, mx0:mx1],
                        ease_out_cubic(q) * depth * 1.4)
            gfx.rounded_rect_blit(frame, dx0, dy0, dx1, dy1, max(2, 6 * depth),
                                  col, (0.12 + 0.5 * ease_out_cubic(q)) * depth)
    if lit_mask.any():
        g = gfx.glow(lit_mask, 24, downscale=4)
        gfx.mix_add(frame, np.broadcast_to(np.asarray(SUCCESS, np.float32) * 1.1,
                                          (H, W, 3)), g * 0.8)
        del g
    del lit_mask
    # a light streak running toward the vanishing point
    q = clamp01(p / 0.8)
    if q > 0:
        y = horizon + 500 * (1 - ease_out_quint(q))
        frame[int(y):int(y) + 2, int(cx) - 200:int(cx) + 200] = \
            np.asarray(SUCCESS, np.float32) * 0.7
    kicker_and_rule(frame, "ADAPTER ONLINE", p, rule_colour=SUCCESS)
    headline(frame, "doors light", p, size=186, delay=0.02)
    headline(frame, "one by one", p, size=186, y=HEAD_Y + 172, delay=0.1, rgb=SUCCESS)
    mono_line(frame, f"01 -> {min(42, lit):02d}", p, rgb=SUCCESS)
    return frame


# --- 09: 32 of 42 ----------------------------------------------------------------------

def scene_32(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.2, grid_alpha=0.1,
                       glow_rgb=SUCCESS, glow_strength=0.08, level=ctx.level(frame_no))
    # a ring of 42 ticks; 32 fill in a wave
    cx, cy = W / 2, H * 0.44
    r = 300
    filled = int(32 * ease_out_cubic(clamp01((p - 0.08) / 0.55)))
    for i in range(42):
        a = -np.pi / 2 + i * 2 * np.pi / 42
        on = i < filled
        x0 = cx + np.cos(a) * (r - 26)
        y0 = cy + np.sin(a) * (r - 26)
        x1 = cx + np.cos(a) * r
        y1 = cy + np.sin(a) * r
        col = SUCCESS if on else MUTED
        m = gfx.line_mask([(x0, y0), (x1, y1)], 5 if on else 2)
        gfx.mix(frame, np.broadcast_to(np.asarray(col, np.float32), (H, W, 3)),
                m * (0.8 if on else 0.28))
    big_number(frame, "32", cx - 70, cy, 420, PAPER, p, delay=0.1, scale_from=1.1)
    q = clamp01((p - 0.3) / 0.3)
    if q > 0:
        gfx.draw_text(frame, "/ 42", cx + 150, cy + 130, "display", 150, MUTED,
                      alpha=ease_out_cubic(q) * 0.9)
    kicker_and_rule(frame, "PROGRESS", p, rule_colour=SUCCESS)
    mono_line(frame, "32 / 42 recovered", p, rgb=SUCCESS)
    return frame


# --- 10: QuixBugs 10/28 ----------------------------------------------------------------

def scene_quixbugs(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.14, grid_alpha=0.08,
                       particle_count=150, glow_rgb=SUCCESS, glow_strength=0.05,
                       level=ctx.level(frame_no))
    cols, rows = 7, 4
    cell, gap = 70, 22
    gw = cols * cell + (cols - 1) * gap
    gh = rows * cell + (rows - 1) * gap
    x0 = W / 2 + 260 - gw / 2
    y0 = H / 2 - gh / 2 + 40
    green = 0
    on_mask = np.zeros((H, W), dtype=np.float32)
    for i in range(28):
        c, r = i % cols, i // cols
        q = clamp01((p - 0.04 - i * 0.014) / 0.18)
        if q <= 0:
            continue
        on = i < 10
        if on:
            green += 1
        e = ease_out_back(q, 1.2)
        s = cell * e
        x = x0 + c * (cell + gap) + (cell - s) / 2
        y = y0 + r * (cell + gap) + (cell - s) / 2
        col = SUCCESS if on else MUTED
        gfx.rounded_rect_blit(frame, x, y, x + s, y + s, 10, col,
                              (0.85 if on else 0.22) * e)
        if on:
            mx0, my0 = max(0, int(x)), max(0, int(y))
            mx1, my1 = min(W, int(x + s) + 1), min(H, int(y + s) + 1)
            if mx1 > mx0 and my1 > my0:
                on_mask[my0:my1, mx0:mx1] = np.maximum(on_mask[my0:my1, mx0:mx1], e)
    if on_mask.any():
        g = gfx.glow(on_mask, 18, downscale=4)
        gfx.mix_add(frame, np.broadcast_to(np.asarray(SUCCESS, np.float32), (H, W, 3)),
                    g * 0.25)
        del g
    del on_mask
    kicker_and_rule(frame, "BENCHMARK", p, rule_colour=SUCCESS)
    headline(frame, "QuixBugs", p, size=150, delay=0.02)
    headline(frame, "10/28", p, size=210, y=HEAD_Y + 150, delay=0.1, rgb=SUCCESS,
             tracking=-6)
    mono_line(frame, "10 / 28 on a benchmark I did not write", p, rgb=MUTED)
    return frame


# --- 11: the honest wash ---------------------------------------------------------------

def scene_honest(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = paper_card(frame_no, t, ctx)
    kicker_and_rule(frame, "HONESTY", p, rgb=MUTED, rule_colour=MUTED)
    headline(frame, "the honest", p, size=170, rgb=INK, delay=0.02)
    headline(frame, "wash", p, size=170, y=HEAD_Y + 160, rgb=MUTED, delay=0.1)
    mono_line(frame, "on a real repo: 0 / 2  vs  0 / 2", p, rgb=INK, size=32)
    mono_line(frame, "reported, not hidden", p, rgb=MUTED, size=26, y=880,
              typing=False)
    return frame


# --- 12: halo-muse-gate ---------------------------------------------------------------

def scene_wordmark(frame_no: int, p: float, t: float, ctx: Ctx) -> np.ndarray:
    frame = atmosphere(frame_no, t, scroll_speed=0.1, horizon=560, grid_alpha=0.12,
                       particle_count=200, glow_rgb=ACCENT, glow_strength=0.1,
                       level=ctx.level(frame_no))
    word = "halo-muse-gate"
    size = 210
    tracking = -5.0
    tw = gfx.text_width(word, "display", size, tracking)
    x = W / 2 - tw / 2
    y = H * 0.44
    mask, bbox = gfx.text_layer(word, "display", size, tracking)
    if bbox[2] > bbox[0]:
        bx0, by0, bx1, by1 = bbox
        sub = mask[by0:by1, bx0:bx1]
        ox, oy = int(x - bx0), int(y - by0)
        q = clamp01(p / 0.5)
        gfx_record(word, "display", size, tracking, ox, oy, (bx0, by0, bx1, by1),
                   PAPER, ease_out_cubic(q))
        gfx._blit_alpha(frame, sub, ox, oy, PAPER, ease_out_cubic(q))
        # a light sweep across the letters
        if p > 0.35:
            s = clamp01((p - 0.35) / 0.4)
            sweep_x = -200 + (bx1 - bx0 + 400) * ease_in_out_cubic(s)
            band = np.exp(-((np.arange(sub.shape[1]) - sweep_x) / 90.0) ** 2)[None, :]
            gfx._blit_alpha(frame, sub * band, ox, oy, ACCENT, 0.9)
        g = gfx.glow(sub, 40, downscale=4)
        gfx.blit_add(frame, g, ox, oy, ACCENT, 0.10 * q)
        del g
    q2 = clamp01((p - 0.4) / 0.3)
    if q2 > 0:
        gfx.draw_text(frame, "github.com/LangerSword/halo-muse-gate", W / 2,
                      H * 0.44 + 250, "mono", 28, MUTED, anchor="center",
                      alpha=ease_out_cubic(q2))
    waveform(frame, ctx, t, ACCENT, y=985, amp=54, alpha=0.4)
    return frame


SCENES = [
    scene_42, scene_first_fault, scene_zero, scene_force, scene_refused, scene_read,
    scene_retry, scene_doors, scene_32, scene_quixbugs, scene_honest, scene_wordmark,
]
