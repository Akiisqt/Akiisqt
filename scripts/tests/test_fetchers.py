"""Tests for config token lookup, font loading, and API/HTML fetchers."""

from __future__ import annotations

import json
import urllib.request
from unittest.mock import patch

from scripts import config, fetchers, fonts


class _FakeResponse:
    def __init__(self, payload: str) -> None:
        self._data = payload.encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestGetToken:
    def test_reads_env_token_with_prefix(self, monkeypatch):
        monkeypatch.setenv("TOKEN", "pat_abc123")
        assert config.get_token() == "github_pat_abc123"

    def test_reads_dotenv_ignoring_comments_and_quotes(self, tmp_path, monkeypatch):
        monkeypatch.delenv("TOKEN", raising=False)
        env_file = tmp_path / ".env"
        env_file.write_text('# comment\nOTHER=1\nTOKEN="pat_from_file"\n', encoding="utf-8")
        monkeypatch.setattr(config, "ROOT_DIR", tmp_path)
        assert config.get_token() == "github_pat_from_file"


class TestLoadSystemFont:
    def test_different_sizes_scale_when_linux_paths_missing(self, monkeypatch):
        monkeypatch.setattr(fonts.os.path, "exists", lambda _p: False)
        small = fonts.load_system_font(10)
        large = fonts.load_system_font(24, bold=True)
        assert large.getbbox("Akiisqt")[3] > small.getbbox("Akiisqt")[3]


class TestFetchOsuStats:
    def test_zero_pads_single_digit_level_progress(self):
        payload = json.dumps({
            "user": {
                "statistics": {
                    "global_rank": 100,
                    "country_rank": 10,
                    "pp": 5000.5,
                    "hit_accuracy": 98.12,
                    "play_count": 12000,
                    "level": {"current": 56, "progress": 5},
                }
            }
        }).replace('"', "&quot;")
        html_doc = f'<div data-initial-data="{payload}"></div>'
        with patch.object(urllib.request, "urlopen", return_value=_FakeResponse(html_doc)):
            res = fetchers.fetch_osu_stats("Akiisqt")
        assert res["level"] == "56.05"
        assert res["global_rank"] == 100

    def test_handles_null_rank_and_progress(self):
        payload = json.dumps({
            "user": {
                "statistics": {
                    "global_rank": None,
                    "country_rank": 10,
                    "pp": 5000.5,
                    "hit_accuracy": 98.12,
                    "play_count": 12000,
                    "level": {"current": 56, "progress": None},
                }
            }
        }).replace('"', "&quot;")
        html_doc = f'<div data-initial-data="{payload}"></div>'
        with patch.object(urllib.request, "urlopen", return_value=_FakeResponse(html_doc)):
            res = fetchers.fetch_osu_stats("Akiisqt", cached_data={"global_rank": 777})
        assert res["global_rank"] == 777
        assert res["level"] == "56.78"


class TestFetchSteamStats:
    def test_parses_xml_and_html_games(self):
        xml_doc = (
            "<profile><mostPlayedGames>"
            "<mostPlayedGame><gameName>Factorio</gameName><hoursOnRecord>120.5</hoursOnRecord></mostPlayedGame>"
            "</mostPlayedGames></profile>"
        )
        html_doc = (
            '<span class="friendPlayerLevelNum">70</span>'
            "<div>200 games in library</div>"
            '<div class="game_info_details">500 hrs on record</div><div class="game_name"><a>Counter-Strike 2</a></div>'
        )
        responses = iter([_FakeResponse(xml_doc), _FakeResponse(html_doc)])
        with patch.object(urllib.request, "urlopen", side_effect=lambda *a, **kw: next(responses)):
            res = fetchers.fetch_steam_stats("akiisqt")
        assert res["level"] == 70
        assert res["games_count"] == 200
        assert res["top_games"][:2] == ["Counter-Strike 2", "Factorio"]


class TestFetchYoutubeMusicStats:
    def test_preserves_utf8_and_survives_malformed_song_row(self):
        browse_data = {
            "contents": {
                "singleColumnBrowseResultsRenderer": {
                    "tabs": [{
                        "tabRenderer": {
                            "content": {
                                "sectionListRenderer": {
                                    "contents": [
                                        {
                                            "musicShelfRenderer": {
                                                "contents": [
                                                    {"musicResponsiveListItemRenderer": {"flexColumns": []}},
                                                    {
                                                        "musicResponsiveListItemRenderer": {
                                                            "flexColumns": [
                                                                {"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": 'Déjà "Vu"'}]}}},
                                                                {"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": "Beyoncé & あ"}]}}},
                                                            ]
                                                        }
                                                    },
                                                ]
                                            }
                                        },
                                        {
                                            "musicCarouselShelfRenderer": {
                                                "header": {"musicCarouselShelfBasicHeaderRenderer": {"title": {"runs": [{"text": "Artists on repeat"}]}}},
                                                "contents": [
                                                    {
                                                        "musicTwoRowItemRenderer": {
                                                            "title": {"runs": [{"text": "Mötley Crüe"}]},
                                                            "subtitle": {"runs": [{"text": "8 hours"}]},
                                                        }
                                                    }
                                                ],
                                            }
                                        },
                                    ]
                                }
                            }
                        }
                    }]
                }
            }
        }
        escaped = (
            json.dumps(browse_data, ensure_ascii=False)
            .replace("\\", "\\\\")
            .replace("'", "\\'")
            .replace("{", r"\x7b")
            .replace("}", r"\x7d")
            .replace('"', r"\x22")
        )
        # Put an unrelated data block before the browse block (and a second one after)
        html_doc = f"<script>ytcfg.set({{data: '{{}}'}}); ytInitialData = {{data: '{escaped}'}};</script>"
        with patch.object(urllib.request, "urlopen", return_value=_FakeResponse(html_doc)):
            res = fetchers.fetch_youtube_music_stats("@Akiisqt")
        assert res["track"] == 'Déjà "Vu"'
        assert res["artist"] == "Beyoncé & あ"
        assert res["artists_hours"] == [("Mötley Crüe", 8)]


class TestFetchGithubStats:
    def test_preserves_real_zero_repositories_and_uses_graphql_for_profile(self):
        seen_urls = []

        def fake_request(url, token, method="GET", data=None):
            seen_urls.append(url)
            if url.endswith("/graphql"):
                return {
                    "data": {
                        "viewer": {
                            "login": "zero_user",
                            "followers": {"totalCount": 3},
                            "repositories": {"totalCount": 0, "nodes": []},
                            "contributionsCollection": {
                                "contributionCalendar": {
                                    "totalContributions": 0,
                                    "weeks": [],
                                }
                            },
                        }
                    }
                }
            if "/search/" in url:
                return {"total_count": 0}
            raise AssertionError(f"Unexpected REST call: {url}")

        with patch.object(fetchers, "request_github", side_effect=fake_request):
            stats = fetchers.fetch_github_stats(token="github_test", default_username="fallback")

        assert stats["username"] == "zero_user"
        assert stats["repositories"] == 0
        assert stats["stars"] == 0
        assert "https://api.github.com/user" not in seen_urls
        assert not any("/repos" in u for u in seen_urls)

    def test_fallback_monthly_contributions_keep_fixed_month_labels(self):
        stats = fetchers.fetch_github_stats(token="", default_username="Akiisqt", cached_data={})
        # Hardcoded floor should always keep the same historical months rather than shifting with today's date
        assert stats["monthly_contributions"][0] == ("Nov", 11)
        assert stats["monthly_contributions"][-2] == ("Sep", 113)
