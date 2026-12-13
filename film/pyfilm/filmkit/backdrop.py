"""Procedural background elements: gradients, perspective grid, particles,
film grain, waveform scope and vignette.

Everything is a pure function of (frame, seed). The heavy static noise tile is
generated once per process and shifted per frame.
"""
from __future__ import annotations

import numpy as np

from . import gfx
from .palette import ACCENT, H, INK, MUTED, PAPER, SUCCESS, W
from .motion import hash_vec

# --- static resources (generated once) ---------------------------------------

_GRAIN_TILE: np.ndarray | None = None
_GRAIN_BIG: np.ndarray | None = None
_GRAIN_SIZE = 256


def grain_tile() -> np.ndarray:
    """A 256x256 monochrome noise tile in -1..1, generated once."""
    global _GRAIN_TILE
    if _GRAIN_TILE is None:
        rng = np.random.default_rng(0x5EED)
        _GRAIN_TILE = rng.standard_normal((_GRAIN_SIZE, _GRAIN_SIZE)).astype(np.float32)
        _GRAIN_TILE = np.clip(_GRAIN_TILE / 3.0, -1.0, 1.0)
    return _GRAIN_TILE


def grain(frame: np.ndarray, frame_no: int, amount: float = 5.0) -> np.ndarray:
    """Add film grain: the static tile shifted per frame.

    A padded tiling (H+tile x W+tile) is built once; each frame is a cheap slice
    at a hash-derived offset, so the grain boils without re-tiling 2 Mpx.
    """
    global _GRAIN_BIG
    if _GRAIN_BIG is None:
        _GRAIN_BIG = np.tile(grain_tile(), (H // _GRAIN_SIZE + 2, W // _GRAIN_SIZE + 2))
    ox = (frame_no * 37) % _GRAIN_SIZE
    oy = (frame_no * 53) % _GRAIN_SIZE
    shifted = _GRAIN_BIG[oy:oy + H, ox:ox + W]
    frame += shifted[..., None] * amount
    np.clip(frame, 0.0, 255.0, out=frame)
    return frame


_VIGNETTE: np.ndarray | None = None


def vignette(frame: np.ndarray, strength: float = 0.55, radius: float = 1250.0) -> np.ndarray:
    """Darken the frame edges with a soft elliptical falloff (cached per process)."""
    global _VIGNETTE
    if _VIGNETTE is None:
        v = gfx.radial_glow(W / 2, H / 2, radius, (0, 0, 0), strength=1.0, falloff=1.6,
                           aspect=0.75)
        _VIGNETTE = 1.0 - (1.0 - v) * strength
    frame *= _VIGNETTE[..., None]
    return frame


# --- gradients ---------------------------------------------------------------

def radial_bg(cx: float, cy: float, radius: float, inner, outer,
              falloff: float = 2.2, downscale: int = 8) -> np.ndarray:
    """A full-frame radial gradient from ``inner`` to ``outer``.

    Computed at 1/downscale resolution and upscaled: a smooth gradient has no
    detail to lose, and this keeps the per-frame cost low.
    """
    w, h = W // downscale, H // downscale
    a = gfx.radial_glow(cx / downscale, cy / downscale, radius / downscale,
                       inner, 1.0, falloff, w=w, h=h, aspect=0.85)
    a = gfx.upscale(a)
    outer_arr = np.asarray(outer, dtype=np.float32)
    inner_arr = np.asarray(inner, dtype=np.float32)
    return outer_arr + (inner_arr - outer_arr) * a[..., None]


# --- perspective grid ----------------------------------------------------------

def perspective_grid(t: float, horizon_y: float = 470.0, vpx: float = 960.0,
                     scroll: float = 0.0, alpha: float = 0.16,
                     spacing: int = 120, n_vert: int = 18,
                     y0: float = 470.0, y1: float = 1080.0) -> np.ndarray:
    """A scrolling floor grid converging on (vpx, horizon_y).

    Returns an alpha map (HxW). Horizontal lines accelerate as they approach the
    viewer (exponential spacing), vertical lines fan from the vanishing point.
    Row-wise numpy writes keep this cheap enough for 1200 frames.
    """
    mask = np.zeros((H, W), dtype=np.float32)
    span = max(1e-6, y1 - horizon_y)
    # horizontal lines: exponential spacing with a scrolling phase
    for i in range(spacing):
        phase = (i + scroll % 1.0) / spacing
        z = phase ** 2.4
        y = horizon_y + span * z
        if y < y0 or y > y1:
            continue
        yy = int(round(y))
        thick = max(1, int(round(1 + 4 * z)))
        lo, hi = max(0, yy), min(H, yy + thick)
        if hi > lo:
            np.maximum(mask[lo:hi], alpha * (0.25 + 0.75 * z), out=mask[lo:hi])
    # vertical lines fanning from the vanishing point, one vectorised write per row
    ys = np.arange(int(horizon_y), min(H, int(y1)), dtype=np.float32)
    depth = (ys - horizon_y) / span
    xs = vpx + np.linspace(-1.0, 1.0, n_vert)[None, :] * 1800.0 * depth[:, None] ** 1.8
    xi = np.clip(xs.astype(np.int32), 1, W - 2)
    row_alpha = alpha * 0.85 * depth
    for r, yy in enumerate(ys.astype(int)):
        vals = row_alpha[r]
        if vals <= 0:
            continue
        np.maximum.at(mask[yy], xi[r] - 1, vals)
        np.maximum.at(mask[yy], xi[r], vals)
        np.maximum.at(mask[yy], xi[r] + 1, vals * 0.6)
    return mask


def grid_layer(t: float, scroll: float, horizon_y: float = 470.0, alpha: float = 0.16,
               colour=MUTED) -> tuple[np.ndarray, np.ndarray]:
    """A grid rendered as an RGB layer plus alpha, ready to mix."""
    a = perspective_grid(t, horizon_y=horizon_y, scroll=scroll, alpha=alpha)
    layer = np.empty((H, W, 3), dtype=np.float32)
    layer[:] = np.asarray(colour, dtype=np.float32)
    return layer, a


# --- particles -----------------------------------------------------------------

def particles(t: float, frame_no: int, count: int = 260, depth_range=(0.35, 1.6)) -> np.ndarray:
    """Hundreds of dots with parallax, as an alpha map (HxW).

    Each particle owns a stable lane (hash-derived), drifts upward at a speed
    proportional to its depth, wraps around, and is drawn by stamping a small
    soft square. Depth also dims and shrinks it.
    """
    mask = np.zeros((H, W), dtype=np.float32)
    rnd = hash_vec(count * 4, 11, 7)
    for i in range(count):
        d = depth_range[0] + (depth_range[1] - depth_range[0]) * rnd[4 * i]
        x0 = rnd[4 * i + 1] * W
        y0 = rnd[4 * i + 2] * H
        speed = 14.0 * d
        y = (y0 - t * speed) % (H + 40) - 20
        x = (x0 + 12.0 * np.sin(t * 0.4 + i) * d) % W
        size = 1 if d < 0.7 else 2 if d < 1.2 else 3
        bright = 0.25 + 0.35 * (d - depth_range[0]) / (depth_range[1] - depth_range[0])
        xi, yi = int(x), int(y)
        mask[max(0, yi):min(H, yi + size), max(0, xi):min(W, xi + size)] = np.maximum(
            mask[max(0, yi):min(H, yi + size), max(0, xi):min(W, xi + size)], bright)
    return mask


# --- waveform scope -------------------------------------------------------------

def waveform_band(score, t: float, n_points: int = 480, span: float = 1.5,
                  cx: float = W / 2, cy: float = 880.0, width: float = 1400.0,
                  amp: float = 90.0, rgb=SUCCESS, alpha: float = 0.9,
                  thickness: int = 2) -> np.ndarray:
    """A reactive waveform: the score's signed peaks around time t, as an RGB layer.

    Each column is a vertical segment between consecutive samples, so the line
    stays continuous; the amplitude comes straight from the score's samples.
    """
    wave = score.waveform(n_points, max(0.0, t - span / 2), t + span / 2)
    layer = np.zeros((H, W, 3), dtype=np.float32)
    xs = np.linspace(cx - width / 2, cx + width / 2, n_points).astype(np.int32)
    colour = np.asarray(rgb, dtype=np.float32) * alpha
    ys = cy - wave * amp
    for i in range(n_points - 1):
        x0, x1 = int(xs[i]), int(xs[i + 1])
        if x1 <= x0 or x1 < 0 or x0 >= W:
            continue
        lo = int(round(min(ys[i], ys[i + 1])))
        hi = int(round(max(ys[i], ys[i + 1]))) + thickness
        lo_c, hi_c = max(0, lo), min(H, hi)
        if hi_c > lo_c:
            layer[lo_c:hi_c, x0:x1] = colour
    return layer


# --- soft scrim for text legibility ------------------------------------------------

def scrim(frame: np.ndarray, cx: float, cy: float, rx: float, ry: float,
          strength: float = 0.72, colour=INK) -> np.ndarray:
    """Darken a soft elliptical area behind text."""
    a = gfx.radial_glow(cx, cy, rx, colour, strength, 1.4, aspect=ry / rx)
    return gfx.mix(frame, np.broadcast_to(np.asarray(colour, np.float32), (H, W, 3)), a)
