"""Background particle systems: stars, shooting stars, triangles, sparkles, streams, skulls."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Sequence

from PIL import ImageDraw

from scripts.config import (
    COLOR_BLUE,
    COLOR_PURPLE,
    COLOR_VIOLET,
    HEIGHT,
    SPARKLE_COUNT,
    TOTAL_FRAMES,
    TRIANGLE_COUNT,
    WIDTH,
)
from scripts.fonts import glyph_supported, twinkle

_STREAM_TOKENS = (
    "EVA-01", "NERV.SYS", "SYNC:99.8%", "MAGI:OK", "0xDEAD",
    "GUNDAM.RX", "ANAHEIM", "NT-D:ON", "E.F.S.F.", "AT_FIELD",
    "0x7F", "BEAM_SABER", "MINOVSKY", "DEAD_CORP", "CALCIUM", "UNIT-02",
)


def build_background_scene(font_bold: Any) -> Dict[str, List[Any]]:
    """Pre-seed deterministic particle positions and velocities for the background loop."""
    rng_stars = random.Random(999)
    stars = []
    for _ in range(75):
        layer = rng_stars.choices((0, 1, 2), weights=(0.5, 0.35, 0.15))[0]
        h_cross, radius, bright_range = (
            ((-1, 0, 1), 1.0, (110, 170)),
            ((-2, -1, 1, 2), 1.5, (170, 220)),
            ((-3, -2, 2, 3), 2.2, (220, 255)),
        )[layer]
        stars.append((
            rng_stars.uniform(0, WIDTH),
            rng_stars.uniform(0, HEIGHT),
            (rng_stars.choice(h_cross) * WIDTH) / TOTAL_FRAMES,
            (rng_stars.choice((-1, 0)) * HEIGHT) / TOTAL_FRAMES,
            radius,
            rng_stars.randint(*bright_range),
            rng_stars.choice((1, 2, 3)),
            rng_stars.uniform(0, 2 * math.pi),
        ))

    shooting = [
        (WIDTH * 0.95, -30, -1.4, 1.0, 110, 1.0, COLOR_PURPLE),
        (WIDTH * 0.55, -40, -1.3, 1.0, 120, 1.0, COLOR_BLUE),
        (WIDTH * 1.15, HEIGHT * 0.25, -1.5, 1.0, 95, 2.0, COLOR_VIOLET),
    ]

    rng_tri = random.Random(727)
    tri_colors = ((255, 102, 170), COLOR_VIOLET, (0, 202, 255), (255, 255, 255))
    triangles = [
        (
            rng_tri.uniform(0, WIDTH), rng_tri.uniform(0, HEIGHT),
            rng_tri.uniform(18, 54), rng_tri.randint(18, 55), rng_tri.choice(tri_colors),
            rng_tri.uniform(8.0, 22.0), rng_tri.choice((1, 2)), rng_tri.uniform(0, 2 * math.pi),
        )
        for _ in range(TRIANGLE_COUNT)
    ]

    rng_sp = random.Random(1337)
    sparkles = [
        (
            rng_sp.uniform(0, WIDTH), rng_sp.uniform(0, HEIGHT),
            (rng_sp.choice((-1, 0, -2)) * HEIGHT) / TOTAL_FRAMES,
            rng_sp.choice((1, 2, 3)), rng_sp.uniform(0, 2 * math.pi),
        )
        for _ in range(SPARKLE_COUNT)
    ]

    rng_st = random.Random(909)
    streams = [
        (
            rng_st.uniform(8, WIDTH - 8), rng_st.uniform(0, HEIGHT),
            (rng_st.choice((-1, -2)) * HEIGHT) / TOTAL_FRAMES,
            rng_st.choice(_STREAM_TOKENS), rng_st.randint(100, 175),
        )
        for _ in range(24)
    ]

    skulls = []
    supported = [g for g in ("☠", "💀", "🦴") if glyph_supported(font_bold, g)]
    if supported:
        rng_sk = random.Random(666)
        skulls = [
            (
                rng_sk.uniform(8, WIDTH - 8), rng_sk.uniform(0, HEIGHT),
                (rng_sk.choice((-1, -2)) * HEIGHT) / TOTAL_FRAMES,
                rng_sk.choice(supported), rng_sk.randint(110, 195),
                rng_sk.choice((1, 2)), rng_sk.uniform(0, 2 * math.pi),
            )
            for _ in range(16)
        ]

    return {
        "stars": stars, "shooting": shooting, "triangles": triangles,
        "sparkles": sparkles, "streams": streams, "skulls": skulls,
    }


def draw_background(
    draw: ImageDraw.ImageDraw, scene: Dict[str, List[Any]],
    frame_idx: int, t: float, star_glyphs: Sequence[str], fonts: Dict[str, Any],
) -> None:
    """Draw all animated background layers for one frame."""
    for x, y, vx, vy, r, bright_max, freq, offset in scene["stars"]:
        sx, sy = (x + vx * frame_idx) % WIDTH, (y + vy * frame_idx) % HEIGHT
        bright = int(bright_max * twinkle(freq, t, offset))
        draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(bright, bright, min(255, int(bright * 1.1)), 240))

    for start_x, start_y, dx, dy, length, speed, color in scene["shooting"]:
        cycle_t = (t * speed) % 1.0
        hx, hy = start_x + (dx * WIDTH) * cycle_t, start_y + (dy * HEIGHT) * cycle_t
        for seg in range(14):
            alpha = 1.0 - (seg / 14)
            sx, sy = hx - dx * length * (seg / 14), hy - dy * length * (seg / 14)
            if 0 <= sx <= WIDTH and 0 <= sy <= HEIGHT:
                fill = (int(color[0] * alpha), int(color[1] * alpha), int(color[2] * alpha), int(255 * alpha))
                draw.line([(sx, sy), (sx + 1, sy + 1)], fill=fill, width=2 if seg < 4 else 1)

    for x, y, r, opacity, color, amp, freq, phase in scene["triangles"]:
        ang = 2.0 * math.pi * freq * t + phase
        cx, cy = (x + (amp * 0.4) * math.cos(ang)) % WIDTH, (y - amp * math.sin(ang)) % HEIGHT
        draw.polygon([(cx, cy - r), (cx + int(r * 0.866), cy + int(r * 0.5)), (cx - int(r * 0.866), cy + int(r * 0.5))], fill=(*color, opacity))

    if star_glyphs:
        n = len(star_glyphs)
        for x, y, vy, freq, offset in scene["sparkles"]:
            sy = (y + vy * frame_idx) % HEIGHT
            alpha = int(190 * twinkle(freq, t, offset))
            glyph = star_glyphs[int((t * freq * n + offset) % n)]
            draw.text((int(x % WIDTH), int(sy)), glyph, font=fonts["small"], fill=(255, 255, 255, alpha))

    for x, y, vy, text, base_alpha in scene["streams"]:
        sy = (y + vy * frame_idx) % HEIGHT
        alpha = int(base_alpha * (0.6 + 0.4 * math.sin(4.0 * math.pi * t + x)))
        draw.text((int(x % WIDTH), int(sy)), text, font=fonts["micro"], fill=(*COLOR_BLUE, alpha))

    for x, y, vy, glyph, base_alpha, freq, offset in scene["skulls"]:
        sy = (y + vy * frame_idx) % HEIGHT
        alpha = int(base_alpha * (0.2 + 0.8 * twinkle(freq, t, offset)))
        draw.text((int(x % WIDTH), int(sy)), glyph, font=fonts["bold"], fill=(240, 240, 255, alpha))
