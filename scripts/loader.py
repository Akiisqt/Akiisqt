"""Main pipeline: load config and cache, fetch stats, render frames, and write GIF."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.cache import load_cache, save_cache
from scripts.cards import (
    draw_about_content, draw_ascii_cat, draw_bottom_characters, draw_connect_content,
    draw_github_activity_sparkline, draw_github_stats_header, draw_glass_box,
    draw_interests_content, draw_osu_hit_circle, draw_osu_stats_grid,
    draw_profile_header, draw_skill_meters, draw_steam_stats_static,
    draw_steam_ticker, draw_window_frame_base, draw_window_glow, draw_ytm_artists_barchart,
)
from scripts.config import (
    ASCII_CAT, BOTTOM_CHARACTERS, CACHE_FILE, COLOR_BLUE, COLOR_GOLD, COLOR_GREEN,
    COLOR_PURPLE, COLOR_VIOLET, COLOR_WHITE, DURATION_SECONDS, FPS, HEIGHT,
    OUTPUT_FILE, PROFILE_FILE, TOTAL_FRAMES, WIDTH, get_token,
)
from scripts.fetchers import fetch_github_stats, fetch_osu_stats, fetch_steam_stats, fetch_youtube_music_stats
from scripts.fonts import glyph_supported, load_system_font, text_renderable
from scripts.particles import build_background_scene, draw_background

_CARD_X, _CARD_Y = 35, 35
_CARD_W, _CARD_H = WIDTH - 70, HEIGHT - 70
_CX, _CY = _CARD_X + 20, _CARD_Y + 48
_RX = _CX + 390
_RW = _CARD_X + _CARD_W - _RX - 20

_BOXES = {
    "cat": (_CX + 265, _CY - 4, 95, 58),
    "about": (_CX, _CY + 62, 360, 145),
    "skills": (_CX, _CY + 219, 360, 118),
    "interests": (_CX, _CY + 349, 360, 115),
    "connect": (_CX, _CY + 476, 360, 116),
    "activity": (_RX, _CY, _RW, 180),
    "osu": (_RX, _CY + 192, _RW, 120),
    "steam": (_RX, _CY + 324, _RW, 105),
    "music": (_RX, _CY + 441, _RW, 151),
}

_BOX_ACCENTS = {
    "cat": (244, 63, 94), "about": COLOR_BLUE, "skills": COLOR_PURPLE,
    "interests": COLOR_PURPLE, "connect": COLOR_BLUE, "activity": COLOR_PURPLE,
    "osu": COLOR_PURPLE, "steam": COLOR_BLUE, "music": COLOR_BLUE,
}

_COLOR_MAP = {
    "purple": COLOR_PURPLE, "blue": COLOR_BLUE, "pink": COLOR_PURPLE,
    "cyan": COLOR_BLUE, "gold": COLOR_GOLD, "violet": COLOR_VIOLET,
    "green": COLOR_GREEN, "white": COLOR_WHITE,
}


def load_profile(profile_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load profile configuration from profile.json, or return minimal defaults."""
    target = profile_path or PROFILE_FILE
    if target.is_file():
        return json.loads(target.read_text(encoding="utf-8"))
    return {
        "profile": {"name": "Akiisqt", "handle": "@Akiisqt", "tagline": "Software Engineer"},
        "about": ["Building cool tools & systems."],
        "skills": ["Python", "TypeScript", "Linux", "Git"],
        "interests": ["Retro Tech", "Gaming"],
    }


def init_fonts() -> Dict[str, Any]:
    """Load the font scale used across cards and particles."""
    return {
        "huge": load_system_font(24, bold=True),
        "title": load_system_font(14, bold=True),
        "stat_val": load_system_font(18, bold=True),
        "stat_sub": load_system_font(16, bold=True),
        "bold": load_system_font(12, bold=True),
        "body": load_system_font(12, bold=False),
        "small": load_system_font(10, bold=False),
        "micro": load_system_font(9, bold=True),
        "cat": load_system_font(12, bold=True),
        "burst": load_system_font(11, bold=True),
    }


def resolve_connect_badges(profile_data: Dict[str, Any]) -> List[Tuple[str, Tuple[int, int, int]]]:
    items = profile_data.get("connect")
    if items:
        return [(item.get("text", ""), _COLOR_MAP.get(item.get("color", "cyan"), COLOR_BLUE)) for item in items]
    p, s, o = profile_data.get("profile", {}), profile_data.get("steam", {}), profile_data.get("osu", {})
    return [
        (f"github.com/{p.get('name', 'Akiisqt')}", COLOR_PURPLE),
        (f"steam/{s.get('custom_url', 'akiisqt')}", COLOR_BLUE),
        (f"osu!/{o.get('username', 'Akiisqt')}", COLOR_PURPLE),
    ]


def build_static_foreground(
    profile_data: Dict[str, Any], stats: Dict[str, Any],
    osu_info: Dict[str, Any], steam_info: Dict[str, Any], fonts: Dict[str, Any],
) -> Image.Image:
    """Render all non-animated window, box, and stat elements once."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    username = stats.get("username", "Akiisqt")
    window_title = profile_data.get("window_title", f"github.com/{username}/{username}/README.md")
    draw_window_frame_base(draw, _CARD_X, _CARD_Y, _CARD_W, _CARD_H, window_title, fonts["title"], fonts["small"])

    titles, labels = profile_data.get("titles", {}), profile_data.get("labels", {})
    for key, rect in _BOXES.items():
        draw_glass_box(draw, *rect, titles.get(key, key).lower(), fonts["micro"], _BOX_ACCENTS[key])

    draw_about_content(draw, *_BOXES["about"], profile_data.get("about", []), fonts["body"])
    ax, ay, aw, _ = _BOXES["activity"]
    draw_github_stats_header(draw, ax, ay, aw, stats, labels, fonts["small"], fonts["stat_val"])
    draw_osu_stats_grid(draw, *_BOXES["osu"][:2], osu_info, labels, fonts)
    sx, sy, sw, _ = _BOXES["steam"]
    draw_steam_stats_static(draw, sx, sy, sw, steam_info, labels, fonts)
    return img


def render_frame(
    frame_idx: int, bg_scene: Dict[str, List[Any]], static_fg: Image.Image,
    profile_data: Dict[str, Any], stats: Dict[str, Any], steam_info: Dict[str, Any],
    artists_hours: Sequence[Tuple[str, int]], fonts: Dict[str, Any],
    star_glyphs: Sequence[str], bottom_chars: Sequence[Sequence[str]],
) -> Image.Image:
    """Render one composited RGBA animation frame."""
    t = frame_idx / TOTAL_FRAMES
    glow_phase = 2.0 * math.pi * t

    base_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    base_draw = ImageDraw.Draw(base_img)
    draw_background(base_draw, bg_scene, frame_idx, t, star_glyphs, fonts)
    draw_window_glow(base_draw, _CARD_X, _CARD_Y, _CARD_W, _CARD_H, glow_phase)

    fg_img = static_fg.copy()
    fg = ImageDraw.Draw(fg_img)

    p = profile_data.get("profile", {})
    draw_profile_header(fg, _CX, _CY, p.get("name", "Akiisqt"), p.get("tagline", ""), star_glyphs, t, fonts["huge"], fonts["body"])
    draw_ascii_cat(fg, *_BOXES["cat"][:2], profile_data.get("cat_ascii", ASCII_CAT), glow_phase, fonts["cat"])

    sk_x, sk_y, sk_w, _ = _BOXES["skills"]
    draw_skill_meters(fg, sk_x + 12, sk_y + 4, sk_w - 25, profile_data.get("skills", []), t, fonts["small"])
    draw_interests_content(fg, *_BOXES["interests"], profile_data.get("interests", []), star_glyphs, t, fonts["small"])
    draw_connect_content(fg, *_BOXES["connect"][:2], resolve_connect_badges(profile_data), t, fonts["small"])

    ax, ay, aw, ah = _BOXES["activity"]
    draw_github_activity_sparkline(fg, ax + 14, ay + 58, aw - 28, ah - 70, stats.get("monthly_contributions", []), t, fonts["micro"])

    ox, oy, _, _ = _BOXES["osu"]
    draw_osu_hit_circle(fg, ox + 38, oy + 60, 18, t, fonts["bold"], fonts["burst"])

    sx, sy, sw, _ = _BOXES["steam"]
    draw_steam_ticker(fg, sx, sy, sw, steam_info.get("top_games", []), t, fonts["small"])

    mx, my, mw, mh = _BOXES["music"]
    draw_ytm_artists_barchart(fg, mx, my + 2, mw, mh - 6, artists_hours, t, fonts["bold"], fonts["small"])
    draw_bottom_characters(fg, _CARD_X, _CARD_Y, _CARD_W, _CARD_H, bottom_chars, t, glow_phase, fonts["small"])

    return Image.alpha_composite(base_img, fg_img)


def save_gif(frames: Sequence[Image.Image], output_path: Optional[Path] = None) -> Path:
    target = output_path or OUTPUT_FILE
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0, disposal=2, optimize=True)
    return target


def run(
    profile_path: Optional[Path] = None, cache_path: Optional[Path] = None,
    output_path: Optional[Path] = None, token: Optional[str] = None,
) -> Path:
    """Run the full fetch -> render -> save pipeline."""
    resolved_token = token if token is not None else get_token()
    profile_data = load_profile(profile_path)
    cache = load_cache(cache_path or CACHE_FILE)

    print("Fetching stats...")
    stats = fetch_github_stats(resolved_token, default_username=profile_data.get("profile", {}).get("name", "Akiisqt"), cached_data=cache.get("github"))
    osu_info = fetch_osu_stats(username=profile_data.get("osu", {}).get("username", "Akiisqt"), cached_data=cache.get("osu"))
    steam_info = fetch_steam_stats(custom_url=profile_data.get("steam", {}).get("custom_url", "akiisqt"), cached_data=cache.get("steam"))
    ytm_info = fetch_youtube_music_stats(handle=profile_data.get("profile", {}).get("handle", "@Akiisqt"), cached_data=cache.get("youtube_music"))

    save_cache({"github": stats, "osu": osu_info, "steam": steam_info, "youtube_music": ytm_info}, cache_path or CACHE_FILE)

    fonts = init_fonts()
    star_glyphs = [g for g in ("✦", "✧", "+", "★", "✵") if glyph_supported(fonts["small"], g)] or ["+", "*"]
    bottom_chars = [c for c in profile_data.get("bottom_characters", BOTTOM_CHARACTERS) if all(text_renderable(fonts["small"], line) for line in c)]

    bg_scene = build_background_scene(fonts["bold"])
    static_fg = build_static_foreground(profile_data, stats, osu_info, steam_info, fonts)

    print(f"Rendering {TOTAL_FRAMES} frames ({FPS} fps, {DURATION_SECONDS}s)...")
    frames = [
        render_frame(i, bg_scene, static_fg, profile_data, stats, steam_info, ytm_info["artists_hours"], fonts, star_glyphs, bottom_chars)
        for i in range(TOTAL_FRAMES)
    ]

    target = save_gif(frames, output_path)
    print(f"Saved {target.name} ({target.stat().st_size / (1024 * 1024):.2f} MB)")
    return target


def main() -> None:
    run()


if __name__ == "__main__":
    main()
