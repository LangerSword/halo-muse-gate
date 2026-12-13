"""Reusable drawing primitives: arrays, compositing, gradients, text, blur.

All functions take and return float32 HxWx3 arrays in 0..255 unless noted.
"""
from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .palette import W, H, font


# --- array basics ------------------------------------------------------------

def solid(rgb: Sequence[float], w: int = W, h: int = H) -> np.ndarray:
    """An opaque frame filled with one colour."""
    out = np.empty((h, w, 3), dtype=np.float32)
    out[:] = np.asarray(rgb, dtype=np.float32)
    return out


def mix(base: np.ndarray, layer: np.ndarray, alpha) -> np.ndarray:
    """Composite ``layer`` over ``base``. ``alpha`` is a scalar or an HxW map.

    Works in place on ``base`` for the map case to avoid full-frame temporaries.
    """
    if np.isscalar(alpha) or (isinstance(alpha, np.ndarray) and alpha.ndim == 0):
        a = float(alpha)
        if a <= 0.0:
            return base
        if a >= 1.0:
            base[...] = layer
            return base
        base += (layer - base) * a
        return base
    a = alpha[..., None].astype(np.float32)
    diff = np.subtract(layer, base, dtype=np.float32)
    diff *= a
    base += diff
    return base


def mix_add(base: np.ndarray, layer: np.ndarray, alpha) -> np.ndarray:
    """Additive composite: ``base + layer * alpha``, clipped at 255."""
    if np.isscalar(alpha) or (isinstance(alpha, np.ndarray) and alpha.ndim == 0):
        a = float(alpha)
        base += layer * a
    else:
        a = alpha[..., None].astype(np.float32)
        tmp = layer * a
        base += tmp
        del tmp
    np.clip(base, 0.0, 255.0, out=base)
    return base


def upscale(a: np.ndarray, w: int = W, h: int = H) -> np.ndarray:
    """Bilinear-resize a 2-D map (or 3-channel image) to w x h, staying float."""
    if a.ndim == 2:
        img = Image.fromarray(a.astype(np.float32), "F").resize(
            (w, h), Image.Resampling.BILINEAR)
        return np.asarray(img, dtype=np.float32)
    chans = [upscale(a[..., c], w, h) for c in range(a.shape[2])]
    return np.stack(chans, axis=-1)


def to_uint8(frame: np.ndarray) -> np.ndarray:
    return np.clip(frame, 0, 255).astype(np.uint8)


# --- radial gradient ---------------------------------------------------------

def radial_glow(cx: float, cy: float, radius: float, rgb: Sequence[float],
                strength: float = 1.0, falloff: float = 2.0,
                w: int = W, h: int = H, aspect: float = 1.0) -> np.ndarray:
    """An HxW radial falloff map (0..1) times ``strength``, useful as an alpha.

    ``aspect`` < 1 squashes the circle vertically (for wide elliptical glows).
    """
    ys = (np.arange(h, dtype=np.float32) - cy) / (radius * aspect)
    xs = (np.arange(w, dtype=np.float32) - cx) / radius
    d2 = ys[:, None] ** 2 + xs[None, :] ** 2
    g = np.exp(-d2 * falloff) * strength
    return np.clip(g, 0.0, 1.0).astype(np.float32)


def linear_ramp(x0: float, x1: float, w: int = W) -> np.ndarray:
    """A 0..1 ramp along x from x0 (0) to x1 (1), clipped, as a 1-D array."""
    xs = np.arange(w, dtype=np.float32)
    return np.clip((xs - x0) / max(1e-6, (x1 - x0)), 0.0, 1.0)


def vertical_ramp(y0: float, y1: float, h: int = H) -> np.ndarray:
    ys = np.arange(h, dtype=np.float32)
    return np.clip((ys - y0) / max(1e-6, (y1 - y0)), 0.0, 1.0)


# --- masks from PIL shapes ---------------------------------------------------

def shape_mask(w: int = W, h: int = H, draw_fn=None) -> np.ndarray:
    """Rasterise an L-mode mask by calling ``draw_fn(ImageDraw)``."""
    img = Image.new("L", (w, h), 0)
    if draw_fn is not None:
        draw_fn(ImageDraw.Draw(img))
    return np.asarray(img, dtype=np.float32) / 255.0


def rounded_rect_mask(x0: float, y0: float, x1: float, y1: float, r: float,
                      w: int = W, h: int = H) -> np.ndarray:
    return shape_mask(w, h, lambda d: d.rounded_rectangle(
        (x0, y0, x1, y1), radius=r, fill=255))


def rounded_rect_blit(frame: np.ndarray, x0: float, y0: float, x1: float, y1: float,
                      r: float, rgb, alpha: float) -> None:
    """Composite a rounded rect without allocating a full-frame mask.

    The mask is rasterised at the rect's own (clipped) size and stamped into
    that region only: the cheap path for many small shapes per frame.
    """
    if alpha <= 0:
        return
    fh, fw = frame.shape[:2]
    cx0, cy0 = max(0, int(np.floor(x0))), max(0, int(np.floor(y0)))
    cx1, cy1 = min(fw, int(np.ceil(x1))), min(fh, int(np.ceil(y1)))
    if cx1 <= cx0 or cy1 <= cy0:
        return
    w, h = cx1 - cx0, cy1 - cy0
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0 - cx0, y0 - cy0, x1 - cx0, y1 - cy0),
                        radius=max(0.0, r), fill=255)
    m = np.asarray(img, dtype=np.float32) / 255.0
    region = frame[cy0:cy1, cx0:cx1]
    region += (np.asarray(rgb, dtype=np.float32) - region) * (m[..., None] * alpha)


def line_mask(points: Iterable[tuple[float, float]], width: float,
              w: int = W, h: int = H) -> np.ndarray:
    pts = list(points)
    return shape_mask(w, h, lambda d: d.line(pts, fill=255, width=max(1, int(round(width)))))


def arc_mask(cx: float, cy: float, radius: float, start: float, end: float,
             width: float, w: int = W, h: int = H, steps: int = 96) -> np.ndarray:
    """An arc as a polyline mask. Angles in degrees, 0 = right, clockwise (screen)."""
    ang = np.radians(np.linspace(start, end, steps))
    pts = [(cx + radius * np.cos(a), cy + radius * np.sin(a)) for a in ang]
    return line_mask(pts, width, w, h)


def circle_mask(cx: float, cy: float, radius: float, w: int = W, h: int = H) -> np.ndarray:
    return shape_mask(w, h, lambda d: d.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius), fill=255))


# --- blur --------------------------------------------------------------------

def blur(a: np.ndarray, radius: float) -> np.ndarray:
    """Gaussian blur a 2-D map or 3-channel image via Pillow."""
    if radius <= 0:
        return a
    if a.ndim == 2:
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")
        out = img.filter(ImageFilter.GaussianBlur(radius))
        return np.asarray(out, dtype=np.float32)
    img = Image.fromarray(to_uint8(a), "RGB")
    out = img.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(out, dtype=np.float32)


def glow(mask: np.ndarray, radius: float, downscale: int = 4) -> np.ndarray:
    """Soft glow of a mask: blur at reduced resolution, then upscale.

    A glow is low-frequency by nature, so quarter-res blur costs a fraction and
    looks the same.
    """
    if downscale <= 1:
        return blur(mask, radius)
    w, h = mask.shape[1] // downscale, mask.shape[0] // downscale
    small = np.asarray(Image.fromarray(mask.astype(np.float32), "F").resize(
        (w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    small = np.asarray(Image.fromarray(np.clip(small, 0, 255).astype(np.uint8), "L")
                       .filter(ImageFilter.GaussianBlur(radius / downscale)),
                       dtype=np.float32) / 255.0
    return upscale(small, mask.shape[1], mask.shape[0])


# --- text --------------------------------------------------------------------

# When enabled, every drawn text element is recorded as (text, kind, size,
# tracking, ox, oy, bbox, rgb, alpha) so a checker can verify the pixels.
_RECORDED: list | None = None


def record_enable() -> None:
    global _RECORDED
    _RECORDED = []


def record_take() -> list:
    global _RECORDED
    out = _RECORDED or []
    _RECORDED = None
    return out


def record(text: str, kind: str, size: int, tracking: float, ox: int, oy: int,
           bbox: tuple[int, int, int, int], rgb, alpha: float) -> None:
    if _RECORDED is not None and alpha > 0.25 and text.strip():
        _RECORDED.append((text, kind, size, tracking, ox, oy, bbox, tuple(rgb), alpha))

def text_layer(text: str, kind: str, size: int, tracking: float = 0.0,
               w: int = W, h: int = H) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Render ``text`` as an alpha mask (HxW). Returns (mask, bbox).

    ``tracking`` adds letter-spacing in px (negative tightens display lines).
    """
    f = font(kind, size)
    if tracking == 0.0:
        img = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(img)
        t0, t1, t2, t3 = d.textbbox((0, 0), text, font=f)
        bbox = (int(t0), int(t1), int(t2), int(t3))
        d.text((0, 0), text, fill=255, font=f)
        mask = np.asarray(img, dtype=np.float32) / 255.0
        return mask, bbox
    widths = [f.getlength(ch) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    img = Image.new("L", (int(np.ceil(total)) + 8, h), 0)
    d = ImageDraw.Draw(img)
    x = 0.0
    for ch, cw in zip(text, widths):
        d.text((x, 0), ch, fill=255, font=f)
        x += cw + tracking
    mask = np.asarray(img, dtype=np.float32) / 255.0
    # bbox: trim to ink
    ys, xs = np.nonzero(mask > 0.05)
    if len(xs) == 0:
        return mask, (0, 0, 0, 0)
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return mask, bbox



def draw_text(frame: np.ndarray, text: str, x: float, y: float, kind: str, size: int,
              rgb: Sequence[float], tracking: float = 0.0, alpha: float = 1.0,
              anchor: str = "left") -> tuple[int, int, int, int]:
    """Draw text onto a frame at (x, y) = top-left of the ink box.

    ``anchor`` 'left' | 'center' shifts x by half the ink width.
    Returns the ink bbox in frame coordinates (x0, y0, x1, y1).
    """
    mask, bbox = text_layer(text, kind, size, tracking)
    if bbox[2] <= bbox[0]:
        return (0, 0, 0, 0)
    bx0, by0, bx1, by1 = bbox
    ink_w = bx1 - bx0
    ox = int(round(x - (ink_w / 2 if anchor == "center" else 0) - bx0))
    oy = int(round(y - by0))
    # crop mask to ink box, composite
    sub = mask[by0:by1, bx0:bx1]
    record(text, kind, size, tracking, ox, oy, (bx0, by0, bx1, by1), rgb, alpha)
    _blit_alpha(frame, sub, ox, oy, rgb, alpha)
    return (ox + bx0, oy + by0, ox + bx0 + ink_w, oy + by0 + (by1 - by0))


def text_width(text: str, kind: str, size: int, tracking: float = 0.0) -> float:
    f = font(kind, size)
    return sum(f.getlength(ch) for ch in text) + tracking * max(0, len(text) - 1)


def text_ink_height(text: str, kind: str, size: int) -> int:
    f = font(kind, size)
    bbox = f.getbbox(text)
    return bbox[3] - bbox[1]


def _blit_alpha(frame: np.ndarray, mask: np.ndarray, ox: int, oy: int,
                rgb: Sequence[float], alpha: float) -> None:
    h, w = mask.shape
    fh, fw = frame.shape[:2]
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(fw, ox + w), min(fh, oy + h)
    if x1 <= x0 or y1 <= y0:
        return
    m = mask[y0 - oy:y1 - oy, x0 - ox:x1 - ox, None] * alpha
    region = frame[y0:y1, x0:x1]
    colour = np.asarray(rgb, dtype=np.float32)
    region += (colour - region) * m


def blit_add(frame: np.ndarray, mask: np.ndarray, ox: int, oy: int,
             rgb: Sequence[float], alpha: float) -> None:
    """Additively stamp a partial-region mask at (ox, oy): frame += rgb * m * a."""
    h, w = mask.shape
    fh, fw = frame.shape[:2]
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(fw, ox + w), min(fh, oy + h)
    if x1 <= x0 or y1 <= y0:
        return
    m = mask[y0 - oy:y1 - oy, x0 - ox:x1 - ox, None] * alpha
    region = frame[y0:y1, x0:x1]
    region += np.asarray(rgb, dtype=np.float32) * m
    np.clip(region, 0.0, 255.0, out=region)
