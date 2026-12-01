"""Font loading and text layout helpers."""

from __future__ import annotations

import math
import os
from typing import Any, List

from PIL import ImageDraw, ImageFont

_BOLD_FONT_PATHS = [
    "/usr/share/fonts/adwaita-mono-fonts/AdwaitaMono-Bold.ttf",
    "/usr/share/fonts/source-foundry-hack-fonts/Hack-Bold.ttf",
    "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Bold.ttf",
    "/usr/share/fonts/google-noto/NotoSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/courbd.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]

_REGULAR_FONT_PATHS = [
    "/usr/share/fonts/adwaita-mono-fonts/AdwaitaMono-Regular.ttf",
    "/usr/share/fonts/source-foundry-hack-fonts/Hack-Regular.ttf",
    "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf",
    "/usr/share/fonts/google-noto/NotoSansMono-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]


def glyph_supported(font: Any, char: str) -> bool:
    """Return True if the font renders a real (non-missing) glyph for char."""
    try:
        mask = font.getmask(char)
        if mask.size == (0, 0):
            return False
        if char != "\uffff":
            return bytes(mask) != bytes(font.getmask("\uffff"))
        return True
    except Exception:
        return False


def text_renderable(font: Any, text: str) -> bool:
    """Return True if every non-whitespace character in text is supported."""
    return all(glyph_supported(font, ch) for ch in text if not ch.isspace())


def load_system_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a monospace system font at the given size, preferring fonts with star glyphs."""
    paths = _BOLD_FONT_PATHS if bold else _REGULAR_FONT_PATHS
    existing = [p for p in paths if os.path.exists(p)]

    for require_star in (True, False):
        for path in existing:
            try:
                font = ImageFont.truetype(path, size)
                if not require_star or glyph_supported(font, "✦"):
                    return font
            except OSError:
                continue

    return ImageFont.load_default(size=size)


def fit_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> str:
    """Truncate text with '...' so its rendered width fits within max_width."""
    if draw.textlength(text, font=font) <= max_width:
        return text

    ellipsis = "..."
    avail = max_width - draw.textlength(ellipsis, font=font)
    if avail <= 0:
        return ellipsis

    for i in range(len(text), 0, -1):
        candidate = text[:i]
        if draw.textlength(candidate, font=font) <= avail:
            return candidate.rstrip() + ellipsis
    return ellipsis


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> List[str]:
    """Wrap text into lines that each fit within max_width."""
    lines: List[str] = []
    curr: List[str] = []
    for word in text.split():
        candidate = " ".join([*curr, word])
        if draw.textlength(candidate, font=font) <= max_width:
            curr.append(word)
        else:
            if curr:
                lines.append(" ".join(curr))
            curr = [word]
    if curr:
        lines.append(" ".join(curr))
    return lines


def clip_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> str:
    """Hard-clip text to fit within max_width without adding an ellipsis."""
    if draw.textlength(text, font=font) <= max_width:
        return text
    for i in range(len(text), 0, -1):
        if draw.textlength(text[:i], font=font) <= max_width:
            return text[:i]
    return ""


def scroll_text(
    draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int, anim_t: float
) -> str:
    """Return a looping marquee slice when text exceeds max_width."""
    if draw.textlength(text, font=font) <= max_width:
        return text

    marquee = text + "   "
    marquee_w = draw.textlength(marquee, font=font)
    if marquee_w <= 0:
        return text

    px_off = marquee_w * anim_t
    char_off = 0
    for i in range(1, len(marquee) + 1):
        if draw.textlength(marquee[:i], font=font) > px_off:
            char_off = i - 1
            break

    return clip_text(draw, (marquee + text)[char_off:], font, max_width)


def twinkle(freq: float, anim_t: float, offset: float) -> float:
    """Smooth sine wave in [0.0, 1.0] for looping glow/twinkle animations."""
    return 0.5 + 0.5 * math.sin(2.0 * math.pi * freq * anim_t + offset)
