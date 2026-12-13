"""Palette, type and timing constants for the recovery pyfilm.

Everything here is static data. The film is a pure function of the frame
number and these constants: no clock, no random state outside seeded RNGs.
"""
from functools import lru_cache

from PIL import ImageFont

# --- palette ---------------------------------------------------------------
INK = (11, 11, 12)
PAPER = (244, 242, 237)
ACCENT = (255, 122, 69)
SUCCESS = (70, 211, 154)
ERROR = (240, 100, 140)
MUTED = (139, 147, 161)
WHITE = (255, 255, 255)

# --- format ----------------------------------------------------------------
W, H = 1920, 1080
FPS = 30
N_SECONDS = 40
N_FRAMES = FPS * N_SECONDS          # 1200
N_BEATS = 12
BEAT_LEN = N_FRAMES // N_BEATS      # 100
ASPECT = H / W

# --- type ------------------------------------------------------------------
FONT_PATHS = {
    "display": "/usr/share/fonts/TTF/LeagueGothic-Regular.ttf",
    "display_cond": "/usr/share/fonts/TTF/LeagueGothic-Condensed.ttf",
    "mono": "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Regular.ttf",
    "mono_bold": "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Bold.ttf",
    "mono_light": "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Light.ttf",
    "sans": ("/home/lakshaya/.local/share/fonts/illogical-impulse-google-sans-flex/"
             "GoogleSansFlex-VariableFont_GRAD,ROND,opsz,slnt,wdth,wght.ttf"),
    "sans_bold": "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
}


@lru_cache(maxsize=128)
def font(kind: str, size: int):
    """Cached TrueType font handle."""
    return ImageFont.truetype(FONT_PATHS[kind], size)
