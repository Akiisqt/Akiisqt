"""Tests for text helpers, cache persistence, and date/GitHub fallback helpers."""

from __future__ import annotations

import datetime
import math
import random
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw, ImageFont

from scripts import cache, fetchers, fonts


def make_draw(width: int = 600, height: int = 100):
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    return ImageDraw.Draw(img)


def default_font():
    return ImageFont.load_default()


class TestGlyphAndTextRenderable:
    def test_ascii_letter_is_supported(self):
        assert fonts.glyph_supported(default_font(), "A") is True

    def test_broken_font_returns_false(self):
        class BadFont:
            def getmask(self, char):
                raise RuntimeError("broken")

        assert fonts.glyph_supported(BadFont(), "A") is False

    def test_notdef_tofu_glyph_returns_false(self):
        class TofuFont:
            def getmask(self, char):
                return default_font().getmask("\uffff")

        assert fonts.glyph_supported(TofuFont(), "✦") is False

    def test_plain_ascii_is_renderable(self):
        assert fonts.text_renderable(default_font(), "hello world") is True
        assert fonts.text_renderable(default_font(), "") is True


class TestTextLayout:
    def test_clip_text_fits_without_ellipsis(self):
        draw = make_draw()
        font = default_font()
        assert fonts.clip_text(draw, "Hi", font, 10_000) == "Hi"
        clipped = fonts.clip_text(draw, "A" * 300, font, 50)
        assert draw.textlength(clipped, font=font) <= 50
        assert "..." not in clipped
        assert fonts.clip_text(draw, "ABC", font, 0) == ""

    def test_fit_text_truncates_with_ellipsis(self):
        draw = make_draw()
        font = default_font()
        assert fonts.fit_text(draw, "Hi", font, 10_000) == "Hi"
        fitted = fonts.fit_text(draw, "A" * 300, font, 50)
        assert fitted.endswith("...")
        assert draw.textlength(fitted, font=font) <= 50
        assert fonts.fit_text(draw, "XYZ", font, 0) == "..."

    def test_scroll_text_loops_and_fits_max_width(self):
        draw = make_draw(800, 100)
        font = default_font()
        assert fonts.scroll_text(draw, "Hi", font, 10_000, 0.5) == "Hi"
        assert fonts.scroll_text(draw, "", font, 100, 0.5) == ""

        long_text = "The quick brown fox jumps over the lazy dog and keeps going on and on"
        slices = {t: fonts.scroll_text(draw, long_text, font, 80, t) for t in (0.0, 0.3, 0.6, 0.9)}
        assert all(draw.textlength(s, font=font) <= 80 for s in slices.values())
        assert len(set(slices.values())) > 1


class TestTwinkle:
    def test_output_in_unit_interval_and_seamless(self):
        rng = random.Random(42)
        for _ in range(500):
            val = fonts.twinkle(rng.uniform(0.5, 4.0), rng.uniform(0.0, 1.0), rng.uniform(0, 2 * math.pi))
            assert 0.0 <= val <= 1.0

        for freq in (1.0, 2.0, 3.0):
            assert abs(fonts.twinkle(freq, 0.0, 0.0) - fonts.twinkle(freq, 1.0, 0.0)) < 1e-9

        assert fonts.twinkle(0.0, 0.7, 0.0) == pytest.approx(0.5)


class TestCache:
    def test_round_trip_and_error_handling(self, tmp_path, capsys):
        cache_file = tmp_path / "cache.json"
        data = {"osu": {"global_rank": 123456}, "github": {"commits": 300}}
        cache.save_cache(data, cache_file)
        assert cache.load_cache(cache_file) == data

        assert cache.load_cache(tmp_path / "missing.json") == {}

        bad = tmp_path / "bad.json"
        bad.write_text("not json {{", encoding="utf-8")
        assert cache.load_cache(bad) == {}

        cache.save_cache({"test": 1}, tmp_path)
        assert "Warning" in capsys.readouterr().err


class TestPast12MonthsAndGithubFallback:
    def test_rolling_12_months(self):
        months = fetchers.get_past_12_months(datetime.datetime(2027, 1, 10, tzinfo=datetime.timezone.utc))
        assert len(months) == 12
        assert months[0] == (2026, 2)
        assert months[-1] == (2027, 1)

    def test_uses_cached_monthly_contributions(self):
        cached = {"monthly_contributions": [["Nov", 10], ["Dec", 20]], "commits": 100, "contributions": 300}
        with patch.object(fetchers, "request_github", return_value=None):
            stats = fetchers.fetch_github_stats(token="", default_username="Akiisqt", cached_data=cached)
        assert stats["monthly_contributions"] == [("Nov", 10), ("Dec", 20)]
        assert stats["contributions"] == 300
