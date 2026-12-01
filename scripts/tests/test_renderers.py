"""Tests for background particles, foreground card drawers, and loader pipeline."""

from __future__ import annotations

import math
import random
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

from scripts import cards, loader, particles
from scripts.config import HEIGHT, WIDTH


def make_canvas(width: int = WIDTH, height: int = HEIGHT) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


class TestBackgroundParticles:
    def test_background_draws_pixels_and_preserves_global_rng(self):
        random.seed(12345)
        expected_next = random.random()

        random.seed(12345)
        fonts = loader.init_fonts()
        scene = particles.build_background_scene(fonts["bold"])
        assert len(scene["stars"]) == 75
        assert len(scene["shooting"]) == 3
        assert len(scene["triangles"]) == 38
        assert len(scene["sparkles"]) == 45
        assert len(scene["streams"]) == 24
        assert random.random() == expected_next

        img, draw = make_canvas()
        particles.draw_background(draw, scene, 15, 0.25, ["✦", "✧", "+"], fonts)
        assert img.getbbox() is not None

    def test_empty_star_glyphs_safe(self):
        fonts = loader.init_fonts()
        scene = particles.build_background_scene(fonts["bold"])
        img, draw = make_canvas()
        particles.draw_background(draw, scene, 0, 0.0, [], fonts)
        assert img.getbbox() is not None


class TestForegroundCards:
    def test_window_frame_and_header_draw_pixels(self):
        img, draw = make_canvas()
        font = ImageFont.load_default(size=12)
        cards.draw_window_frame_base(draw, 35, 35, 790, 690, "github.com/Akiisqt", font, font)
        cards.draw_window_glow(draw, 35, 35, 790, 690, math.pi / 2)
        cards.draw_profile_header(draw, 55, 83, "Akiisqt", "Bio tagline", ["✦"], 0.25, font, font)
        assert img.getbbox() is not None

    def test_about_clips_overflowing_lines(self):
        # Box height 50 only fits ~2 lines starting at y+16; extra lines must not draw below y+50
        img, draw = make_canvas(400, 200)
        font = ImageFont.load_default(size=12)
        long_about = ["Line one", "Line two", "Line three", "Line four", "Line five"]
        cards.draw_about_content(draw, 10, 10, 360, 50, long_about, font)
        bbox = img.getbbox()
        assert bbox is not None
        assert bbox[3] <= 60

    def test_osu_level_truncates_not_rounds(self):
        # Verify Lv.56 (not Lv.57) is rendered for level "56.83"
        img_floor, draw_floor = make_canvas(400, 140)
        img_exact, draw_exact = make_canvas(400, 140)
        fonts = loader.init_fonts()
        info_83 = {"country_rank": 1, "play_count": 2, "accuracy": 90.0, "pp": 100.0, "global_rank": 5, "level": "56.83"}
        info_00 = {**info_83, "level": "56.00"}
        cards.draw_osu_stats_grid(draw_floor, 10, 10, info_83, {}, fonts)
        cards.draw_osu_stats_grid(draw_exact, 10, 10, info_00, {}, fonts)
        assert img_floor.tobytes() == img_exact.tobytes()

    def test_sparkline_skills_music_and_bottom_chars_draw_pixels(self):
        fonts = loader.init_fonts()
        for fn in (
            lambda d: cards.draw_github_activity_sparkline(d, 10, 10, 350, 80, [("Nov", 11), ("Dec", 0), ("Sep", 113)], 0.5, fonts["micro"]),
            lambda d: cards.draw_skill_meters(d, 10, 10, 335, ["Python", "Extremely Long Skill Name Overflow"], 0.4, fonts["small"]),
            lambda d: cards.draw_interests_content(d, 10, 10, 360, 115, ["Gaming", "Rock"], ["✦", "+"], 0.2, fonts["small"]),
            lambda d: cards.draw_connect_content(d, 10, 10, [("github.com/Akiisqt", (168, 85, 247))], 0.3, fonts["small"]),
            lambda d: cards.draw_ytm_artists_barchart(d, 10, 10, 380, 145, [("Linkin Park", 5), ("Disturbed", 2)], 0.5, fonts["bold"], fonts["small"]),
            lambda d: cards.draw_osu_hit_circle(d, 60, 60, 18, 0.1, fonts["bold"], fonts["burst"]),
            lambda d: cards.draw_steam_ticker(d, 10, 10, 380, ["Factorio", "CS2"], 0.2, fonts["small"]),
            lambda d: cards.draw_bottom_characters(d, 35, 35, 790, 690, [[r"(\_/)", r"(o.o)"], []], 0.5, math.pi, fonts["small"]),
        ):
            img, draw = make_canvas()
            fn(draw)
            assert img.getbbox() is not None


class TestLoaderPipeline:
    def test_load_profile_fallback_and_render_frame(self, tmp_path):
        profile = loader.load_profile(tmp_path / "missing.json")
        assert profile["profile"]["name"] == "Akiisqt"

        real_profile = loader.load_profile()
        fonts = loader.init_fonts()
        stats = {"username": "Akiisqt", "commits": 254, "contributions": 182, "repositories": 22, "stars": 15, "monthly_contributions": [("Nov", 10), ("Dec", 20)]}
        osu_info = {"country_rank": 1000, "play_count": 500, "accuracy": 95.0, "pp": 2000.0, "global_rank": 5000, "level": "56.83"}
        steam_info = {"level": 50, "games_count": 100, "top_games": ["Game A", "Game B"]}
        artists = [("Artist 1", 10)]

        bg_scene = particles.build_background_scene(fonts["bold"])
        static_fg = loader.build_static_foreground(real_profile, stats, osu_info, steam_info, fonts)
        frame = loader.render_frame(0, bg_scene, static_fg, real_profile, stats, steam_info, artists, fonts, ["✦", "+"], [[r"(\_/)", r"(o.o)"]])

        assert frame.size == (WIDTH, HEIGHT)
        assert frame.mode == "RGBA"
        assert frame.getbbox() is not None

        out = loader.save_gif([frame, frame], tmp_path / "out.gif")
        assert out.is_file() and out.stat().st_size > 0
