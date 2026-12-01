"""Foreground UI primitives and card drawing functions."""

from __future__ import annotations

import math
from typing import Any, Dict, Sequence, Tuple

from PIL import ImageDraw

from scripts.config import (
    ASCII_CAT,
    COLOR_BLUE,
    COLOR_GLASS_BOX,
    COLOR_GLASS_TITLE,
    COLOR_GLASS_WINDOW,
    COLOR_GOLD,
    COLOR_GREEN,
    COLOR_MUTED,
    COLOR_PILL_BG,
    COLOR_PILL_BORDER,
    COLOR_PURPLE,
    COLOR_RED,
    COLOR_WHITE,
)
from scripts.fonts import fit_text, scroll_text, wrap_text


def draw_glass_box(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
    title: str, font_title: Any, accent: Tuple[int, int, int] = COLOR_PURPLE,
) -> None:
    """Draw a translucent HUD container with corner brackets and an angled title tab."""
    draw.rectangle([x, y, x + w, y + h], fill=COLOR_GLASS_BOX, outline=(*accent, 200), width=1)
    draw.rectangle([x, y, x + 4, y + h], fill=(*accent, 240))

    c, bright = 8, (*accent, 255)
    for seg in (
        [(x + w - c, y), (x + w, y)], [(x + w, y), (x + w, y + c)],
        [(x, y + h - c), (x, y + h)], [(x, y + h), (x + c, y + h)],
        [(x + w - c, y + h), (x + w, y + h)], [(x + w, y + h - c), (x + w, y + h)],
    ):
        draw.line(seg, fill=bright, width=2)

    tab_x, tab_y, tab_h, skew = x + 12, y - 9, 18, 8
    tab_w = int(draw.textlength(title, font=font_title)) + 24
    poly = [(tab_x + skew, tab_y), (tab_x + tab_w, tab_y), (tab_x + tab_w - skew, tab_y + tab_h), (tab_x, tab_y + tab_h)]
    draw.polygon(poly, fill=(*accent, 235))
    tx = tab_x + (tab_w - int(draw.textlength(title, font=font_title))) // 2
    draw.text((tx, tab_y + 2), title, font=font_title, fill=(10, 8, 16))


def draw_window_frame_base(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
    title: str, font_title: Any, font_small: Any,
) -> None:
    draw.rectangle([x - 1, y - 1, x + w + 1, y + h + 1], outline=(*COLOR_PURPLE, 240), width=2)
    draw.rectangle([x, y, x + w, y + h], fill=COLOR_GLASS_WINDOW)

    bk, cyan = 16, (*COLOR_BLUE, 255)
    for seg in (
        [(x - 8, y), (x + bk, y)], [(x, y - 8), (x, y + bk)],
        [(x + w - bk, y), (x + w + 8, y)], [(x + w, y - 8), (x + w, y + bk)],
        [(x - 8, y + h), (x + bk, y + h)], [(x, y + h - bk), (x, y + h + 8)],
        [(x + w - bk, y + h), (x + w + 8, y + h)], [(x + w, y + h - bk), (x + w, y + h + 8)],
    ):
        draw.line(seg, fill=cyan, width=2)

    draw.rectangle([x, y, x + w, y + 36], fill=COLOR_GLASS_TITLE)
    draw.line([x, y + 36, x + w, y + 36], fill=(*COLOR_PURPLE, 220), width=1)

    btn_x, btn_y = x + w - 75, y + 10
    draw.text((btn_x, btn_y), "[_]", font=font_small, fill=COLOR_PURPLE)
    draw.text((btn_x + 24, btn_y), "[□]", font=font_small, fill=COLOR_BLUE)
    draw.text((btn_x + 48, btn_y), "[✕]", font=font_small, fill=COLOR_RED)
    draw.text((x + 14, y + 9), fit_text(draw, title, font_title, w - 100), font=font_title, fill=COLOR_WHITE)


def draw_window_glow(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, glow_phase: float) -> None:
    scale = (180 + 75 * math.sin(glow_phase)) / 255
    glow = (int(COLOR_PURPLE[0] * scale), int(COLOR_PURPLE[1] * scale), int(COLOR_PURPLE[2] * scale), 240)
    draw.rectangle([x - 3, y - 3, x + w + 3, y + h + 3], outline=glow, width=1)


def draw_profile_header(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, name: str, tagline: str,
    star_glyphs: Sequence[str], t: float, font_huge: Any, font_body: Any,
) -> None:
    star = star_glyphs[int((t * len(star_glyphs)) % len(star_glyphs))] if star_glyphs else "✦"
    draw.text((cx, cy), f"{star} {name} {star}", font=font_huge, fill=COLOR_WHITE)
    draw.text((cx, cy + 32), scroll_text(draw, tagline, font_body, 255, t), font=font_body, fill=COLOR_PURPLE)


def draw_ascii_cat(
    draw: ImageDraw.ImageDraw, x: int, y: int, lines: Sequence[str], glow_phase: float, font_cat: Any,
) -> None:
    cat_glow = int(210 + 45 * math.sin(glow_phase))
    for idx, line in enumerate(lines or ASCII_CAT):
        draw.text((x + 12, y + 12 + idx * 13), line, font=font_cat, fill=(cat_glow, 45, 70, 245))


def draw_about_content(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, about_lines: Sequence[str], font_body: Any,
) -> None:
    line_y, max_y = y + 16, y + h - 6
    for bullet in about_lines:
        for idx, subline in enumerate(wrap_text(draw, bullet, font_body, w - 30)):
            if line_y + 15 > max_y:
                return
            prefix = "» " if idx == 0 else "  "
            draw.text((x + 12, line_y), f"{prefix}{subline}", font=font_body, fill=COLOR_WHITE)
            line_y += 15
        line_y += 2


def draw_skill_meters(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, skills: Sequence[str], t: float, font: Any,
) -> None:
    """Draw animated skill proficiency bars in a 2-column grid."""
    col_w = (w - 14) // 2
    proficiencies = (95, 90, 88, 85, 92, 86, 90, 84)
    for idx, skill in enumerate(skills[:8]):
        col, row = idx % 2, idx // 2
        sx, sy = x + col * (col_w + 14), y + 16 + row * 24
        draw.text((sx, sy), scroll_text(draw, skill, font, 90, t), font=font, fill=COLOR_WHITE)

        mx, mw = sx + 95, col_w - 98
        pct = proficiencies[idx % len(proficiencies)]
        fill_w = int((pct / 100.0) * mw * (0.96 + 0.04 * math.sin(2 * math.pi * t + idx * 0.6)))
        draw.rectangle([mx, sy + 3, mx + mw, sy + 11], fill=(40, 30, 56, 180), outline=(80, 55, 110), width=1)
        draw.rectangle([mx, sy + 3, mx + fill_w, sy + 11], fill=(*(COLOR_PURPLE if col == 0 else COLOR_BLUE), 230))


def draw_interests_content(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
    interests: Sequence[str], star_glyphs: Sequence[str], t: float, font_small: Any,
) -> None:
    if not interests:
        return
    cols, row_h, pad_x, pad_top, col_gap = 2, 24, 14, 18, 10
    rows = (len(interests) + cols - 1) // cols
    row_gap = (h - pad_top - 14 - rows * row_h) // max(1, rows - 1) if rows > 1 else 0
    col_w = (w - 2 * pad_x - col_gap) // cols
    n_glyphs = len(star_glyphs)

    for idx, item in enumerate(interests):
        px = x + pad_x + (idx % cols) * (col_w + col_gap)
        py = y + pad_top + (idx // cols) * (row_h + row_gap)
        star = star_glyphs[int((t * 5 + idx * 1.6) % n_glyphs)] if n_glyphs else "✦"
        label = scroll_text(draw, f"{star} {item}", font_small, col_w - 12, t)
        draw.rectangle([px, py, px + col_w, py + row_h], fill=COLOR_PILL_BG, outline=COLOR_PILL_BORDER, width=1)
        draw.text((px + int((col_w - draw.textlength(label, font=font_small)) / 2), py + 5), label, font=font_small, fill=COLOR_GREEN)


def draw_connect_content(
    draw: ImageDraw.ImageDraw, x: int, y: int,
    badges: Sequence[Tuple[str, Tuple[int, int, int]]], t: float, font_small: Any,
) -> None:
    col_w = 162
    for idx, (text, color) in enumerate(badges[:6]):
        bx = x + 12 + (idx % 2) * (col_w + 12)
        by = y + 16 + (idx // 2) * 30
        draw.rectangle([bx, by, bx + col_w, by + 21], fill=(36, 24, 54, 200), outline=(85, 60, 120), width=1)
        draw.text((bx + 8, by + 4), scroll_text(draw, text, font_small, col_w - 14, t), font=font_small, fill=color)


def draw_github_activity_sparkline(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
    data: Sequence[Tuple[Any, int]], progress: float, font: Any,
) -> None:
    """Draw the 12-month GitHub contribution bar chart and trend line."""
    draw.rectangle([x, y, x + w, y + h], fill=(20, 15, 30, 150), outline=(70, 50, 95, 180), width=1)
    if not data:
        return

    max_val = max(1, max(c for _, c in data))
    half_val = round(max_val / 2) if max_val > 1 else 0
    max_str, half_str = f"{max_val:,}", f"{half_val:,}"
    max_w, half_w = draw.textlength(max_str, font=font), draw.textlength(half_str, font=font)
    y_axis_w = max(18, int(max(max_w, half_w)) + 6)

    chart_x, chart_w = x + y_axis_w, w - y_axis_w - 6
    bars = len(data)
    bar_w = (chart_w - 12) // bars
    start_x = chart_x + (chart_w - (bars * bar_w - 4)) // 2

    base_y, plot_h = y + h - 16, h - 22
    y_max_line, y_half_line = base_y - plot_h, base_y - plot_h // 2

    draw.line([(chart_x + 2, y_max_line), (x + w - 8, y_max_line)], fill=(70, 50, 95, 80), width=1)
    draw.line([(chart_x + 2, y_half_line), (x + w - 8, y_half_line)], fill=(70, 50, 95, 80), width=1)
    draw.text((chart_x - int(max_w) - 3, y_max_line - 5), max_str, font=font, fill=COLOR_MUTED)
    draw.text((chart_x - int(half_w) - 3, y_half_line - 5), half_str, font=font, fill=COLOR_MUTED)

    points = []
    for i, (m_raw, val) in enumerate(data):
        bx = start_x + i * bar_w
        if val > 0:
            pulse = 1.0 + 0.05 * math.sin(2 * math.pi * progress + i * 0.5)
            by = base_y - max(2, int((val / max_val) * plot_h * pulse))
            draw.rectangle([bx, by, bx + bar_w - 4, base_y], fill=(0, 202, 255, 190))
        else:
            by = base_y
            draw.rectangle([bx, base_y - 1, bx + bar_w - 4, base_y], fill=(45, 55, 80, 140))

        lbl = str(m_raw)[:3]
        center = bx + (bar_w - 4) / 2
        draw.text((int(center - draw.textlength(lbl, font=font) / 2), y + h - 13), lbl, font=font, fill=COLOR_MUTED)
        points.append((int(center), by))

    for idx in range(len(points) - 1):
        draw.line([points[idx], points[idx + 1]], fill=(*COLOR_PURPLE, 240), width=2)
    for px, py in points:
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(255, 255, 255, 255))


def draw_github_stats_header(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int,
    stats: Dict[str, Any], labels: Dict[str, str], font_small: Any, font_stat_val: Any,
) -> None:
    entries = (
        (labels.get("commits", "commits"), f"{stats.get('commits', 0):,}", COLOR_BLUE),
        (labels.get("contributions", labels.get("contribs", "contributions")), f"{stats.get('contributions', 0):,}", COLOR_PURPLE),
        (labels.get("repos", "repos"), f"{stats.get('repositories', 0):,}", COLOR_PURPLE),
        (labels.get("stars", "stars"), f"{stats.get('stars', 0):,}", COLOR_GOLD),
    )
    span = w / len(entries)
    for idx, (label, val, color) in enumerate(entries):
        center = x + (idx + 0.5) * span
        draw.text((int(center - draw.textlength(label, font=font_small) / 2), y + 16), label.lower(), font=font_small, fill=COLOR_MUTED)
        draw.text((int(center - draw.textlength(val, font=font_stat_val) / 2), y + 29), val, font=font_stat_val, fill=color)


def draw_osu_hit_circle(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int,
    progress: float, font_logo: Any, font_burst: Any,
) -> None:
    r = int(radius * (1.0 + 0.08 * math.sin(2 * math.pi * progress)))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(235, 47, 120, 230), outline=(255, 255, 255, 255), width=3)
    draw.ellipse([cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3], outline=(*COLOR_PURPLE, 190), width=1)

    beat_t = (progress * 2.0) % 1.0
    app_r = int(r * (2.4 - 1.4 * beat_t))
    draw.ellipse([cx - app_r, cy - app_r, cx + app_r, cy + app_r], outline=(*COLOR_BLUE, int(220 * beat_t)), width=2)
    draw.text((cx - int(draw.textlength("osu!", font=font_logo)) // 2, cy - 7), "osu!", font=font_logo, fill=COLOR_WHITE)

    if beat_t < 0.35:
        alpha = int(255 * (1.0 - beat_t / 0.35))
        draw.text((cx - 14, cy - r - 10 - int(12 * (beat_t / 0.35))), "300", font=font_burst, fill=(94, 234, 212, alpha))


def draw_osu_stats_grid(
    draw: ImageDraw.ImageDraw, x: int, y: int,
    osu_info: Dict[str, Any], labels: Dict[str, str], fonts: Dict[str, Any],
) -> None:
    col_w, base_x = 92, x + 72
    rows = (
        (labels.get("country", "country"), f"#{osu_info.get('country_rank', 0):,}", fonts["stat_val"], COLOR_PURPLE),
        (labels.get("plays", "plays"), f"{int(osu_info.get('play_count', 0)):,}", fonts["stat_sub"], COLOR_WHITE),
        (labels.get("accuracy", "accuracy"), f"{float(osu_info.get('accuracy', 0.0)):.2f}%", fonts["stat_val"], COLOR_GOLD),
        (labels.get("performance", "performance"), f"{round(float(osu_info.get('pp', 0.0))):,}pp", fonts["stat_val"], COLOR_BLUE),
        (labels.get("global", "global"), f"#{osu_info.get('global_rank', 0):,}", fonts["stat_sub"], COLOR_PURPLE),
        (labels.get("level", "level"), f"Lv.{int(float(osu_info.get('level', 0.0)))}", fonts["stat_sub"], COLOR_BLUE),
    )
    for idx, (lbl, val, val_font, color) in enumerate(rows):
        cx, cy = base_x + (idx % 3) * col_w, y + 16 + (idx // 3) * 40
        draw.text((cx, cy), lbl.lower(), font=fonts["small"], fill=COLOR_MUTED)
        draw.text((cx, cy + 13), val, font=val_font, fill=color)


def draw_steam_stats_static(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int,
    steam_info: Dict[str, Any], labels: Dict[str, str], fonts: Dict[str, Any],
) -> None:
    col_w = (w - 28) // 3
    cols = (
        (labels.get("steam_level", "level").lower(), f"Lv. {steam_info.get('level', 0)}", COLOR_BLUE),
        (labels.get("steam_games", "games").lower(), f"{steam_info.get('games_count', 0)}+", COLOR_GOLD),
        (labels.get("steam_community", "community").lower(), labels.get("steam_verified", "Verified"), COLOR_GREEN),
    )
    for idx, (lbl, val, color) in enumerate(cols):
        cx = x + 14 + idx * col_w
        draw.text((cx, y + 16), lbl, font=fonts["small"], fill=COLOR_MUTED)
        draw.text((cx, y + 29), val, font=fonts["stat_val"], fill=color)
    draw.text((x + 14, y + 62), f"{labels.get('steam_top', 'top').lower()} »", font=fonts["micro"], fill=COLOR_PURPLE)


def draw_steam_ticker(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int,
    top_games: Sequence[str], t: float, font_small: Any,
) -> None:
    safe = scroll_text(draw, "  ✦  ".join(top_games[:3]), font_small, w - 95, t)
    draw.text((x + 80, y + 62), safe, font=font_small, fill=COLOR_WHITE)


def draw_ytm_artists_barchart(
    draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
    artists_hours: Sequence[Tuple[str, int]], t: float, font_bold: Any, font_small: Any,
) -> None:
    """Draw top listening artists with animated horizontal bars."""
    if not artists_hours:
        return
    max_hrs = max(hrs for _, hrs in artists_hours) or 1
    count = min(5, len(artists_hours))
    row_h = (h - 22) // count
    bar_end_x, bar_track_w = x + w - 46, 78
    bar_x = bar_end_x - bar_track_w
    name_max_w = bar_x - (x + 36) - 10

    for i, (name, hrs) in enumerate(artists_hours[:count]):
        ry = y + 14 + i * row_h
        draw.text((x + 14, ry), f"#{i + 1}", font=font_bold, fill=COLOR_PURPLE)
        draw.text((x + 36, ry), scroll_text(draw, name, font_bold, name_max_w, t), font=font_bold, fill=COLOR_WHITE)
        fill_w = max(10, int((hrs / max_hrs) * bar_track_w * (0.95 + 0.05 * math.sin(2 * math.pi * t + i * 0.8))))
        draw.rectangle([bar_x, ry + 2, bar_end_x, ry + 12], fill=(40, 28, 58, 200), outline=(70, 50, 90), width=1)
        draw.rectangle([bar_x, ry + 2, bar_x + fill_w, ry + 12], fill=(*(COLOR_PURPLE if i != 1 else COLOR_BLUE), 235))
        draw.text((bar_end_x + 8, ry + 1), f"{hrs}h", font=font_small, fill=COLOR_GOLD)


def draw_bottom_characters(
    draw: ImageDraw.ImageDraw, card_x: int, card_y: int, card_w: int, card_h: int,
    bottom_chars: Sequence[Sequence[str]], t: float, glow_phase: float, font_small: Any,
) -> None:
    if not bottom_chars:
        return
    ledge_y, n = card_y + card_h - 14, len(bottom_chars)
    for idx, lines in enumerate(bottom_chars):
        if not lines:
            continue
        cx = int(card_x + (idx + 0.5) * (card_w / n) - max(draw.textlength(line, font=font_small) for line in lines) / 2)
        bounce = int(2 * math.sin(2 * math.pi * t * 2 + idx * 1.2))
        alpha = int(210 + 45 * math.sin(glow_phase + idx * 0.8))
        red = int(210 + 45 * math.sin(glow_phase + idx * 0.6))
        for l_idx, line in enumerate(lines):
            draw.text((cx, ledge_y - (len(lines) - 1 - l_idx) * 11 + bounce), line, font=font_small, fill=(red, 45, 65, alpha))
