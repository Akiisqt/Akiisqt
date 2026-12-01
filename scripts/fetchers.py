"""Fetch live GitHub, osu!, Steam, and YouTube Music stats with cache fallbacks."""

from __future__ import annotations

import calendar
import datetime
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

_DEFAULT_MONTHLY_FLOOR: List[Tuple[str, int]] = [
    ("Nov", 11), ("Dec", 0), ("Jan", 0), ("Feb", 0),
    ("Mar", 0), ("Apr", 2), ("May", 0), ("Jun", 0),
    ("Jul", 0), ("Aug", 7), ("Sep", 113), ("Oct", 49),
]

_DEFAULT_ARTISTS: List[Tuple[str, int]] = [
    ("The Presidents of The USA", 6),
    ("Linkin Park", 5),
    ("Disturbed", 1),
    ("System of A Down", 1),
    ("Red Hot Chili Peppers", 1),
]


def get_past_12_months(reference_date: Optional[datetime.datetime] = None) -> List[Tuple[int, int]]:
    """Return 12 (year, month) tuples ending at reference_date."""
    if reference_date is None:
        reference_date = datetime.datetime.now(datetime.timezone.utc)
    months = []
    for i in range(11, -1, -1):
        m_idx = reference_date.month - 1 - i
        months.append((reference_date.year + (m_idx // 12), (m_idx % 12) + 1))
    return months


def request_github(url: str, token: str, method: str = "GET", data: Optional[dict] = None) -> Any:
    """Send a GitHub REST or GraphQL request and return parsed JSON, or None on error."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "akiisqt-profile-stats",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = json.dumps(data).encode("utf-8") if data is not None else None
    if body:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, headers=headers, method=method, data=body)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except Exception as e:
        print(f"[Warning] GitHub request failed for {url}: {e}", file=sys.stderr)
        return None


def _decode_ytm_js_string(raw: str) -> str:
    """Decode JS single-quoted string escapes without corrupting UTF-8 characters."""
    def _replace(match: re.Match[str]) -> str:
        tok = match.group(1)
        if tok.startswith("x"):
            return chr(int(tok[1:], 16))
        return tok

    return re.sub(r"\\(\\|x[0-9a-fA-F]{2}|'|/)", _replace, raw)


def fetch_github_stats(
    token: str, default_username: str = "Akiisqt", cached_data: Optional[dict] = None
) -> Dict[str, Any]:
    """Fetch GitHub summary metrics and 12-month contribution history."""
    ca = cached_data or {}
    past_months = get_past_12_months()

    username = default_username
    followers: Optional[int] = None
    repo_count: Optional[int] = None
    total_stars: Optional[int] = None
    monthly_contributions: List[Tuple[str, int]] = []
    total_contributions: Optional[int] = None

    if token:
        y_start, m_start = past_months[0]
        y_end, m_end = past_months[-1]
        last_day = calendar.monthrange(y_end, m_end)[1]
        from_date = f"{y_start}-{m_start:02d}-01T00:00:00Z"
        to_date = f"{y_end}-{m_end:02d}-{last_day:02d}T23:59:59Z"

        gql_query = {
            "query": f"""
            query {{
              viewer {{
                login
                followers {{ totalCount }}
                repositories(first: 100, ownerAffiliations: OWNER) {{
                  totalCount
                  nodes {{ stargazerCount }}
                }}
                contributionsCollection(from: "{from_date}", to: "{to_date}") {{
                  contributionCalendar {{
                    totalContributions
                    weeks {{
                      contributionDays {{ date contributionCount }}
                    }}
                  }}
                }}
              }}
            }}
            """
        }
        res = request_github("https://api.github.com/graphql", token, method="POST", data=gql_query)
        viewer = (res or {}).get("data", {}).get("viewer") if isinstance(res, dict) else None
        if viewer:
            username = viewer.get("login") or username
            followers = (viewer.get("followers") or {}).get("totalCount")
            repos_node = viewer.get("repositories") or {}
            if "totalCount" in repos_node:
                repo_count = repos_node["totalCount"]
                total_stars = sum(n.get("stargazerCount", 0) for n in repos_node.get("nodes") or [])

            cal = (viewer.get("contributionsCollection") or {}).get("contributionCalendar") or {}
            month_counts = {f"{y}-{m:02d}": 0 for y, m in past_months}
            for week in cal.get("weeks", []):
                for day in week.get("contributionDays", []):
                    prefix = day.get("date", "")[:7]
                    if prefix in month_counts:
                        month_counts[prefix] += day.get("contributionCount", 0)

            monthly_contributions = [
                (datetime.date(y, m, 1).strftime("%b"), month_counts[f"{y}-{m:02d}"])
                for y, m in past_months
            ]
            cal_total = cal.get("totalContributions")
            total_contributions = cal_total if cal_total is not None else sum(c for _, c in monthly_contributions)

    if repo_count is None:
        repos_data = request_github(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner", token)
        if isinstance(repos_data, list):
            repo_count = len(repos_data)
            total_stars = sum(r.get("stargazers_count", 0) for r in repos_data if isinstance(r, dict))

    def _search_count(query: str, cache_key: str, floor: int) -> int:
        url = "https://api.github.com/search/" + query.format(user=urllib.parse.quote(username))
        res = request_github(url, token)
        if isinstance(res, dict) and "total_count" in res:
            return int(res["total_count"])
        cached_val = ca.get(cache_key)
        return int(cached_val) if cached_val is not None else floor

    total_commits = _search_count("commits?q=author:{user}", "commits", 254)
    total_prs = _search_count("issues?q=author:{user}+type:pr", "pull_requests", 7)
    total_issues = _search_count("issues?q=author:{user}+type:issue", "issues", 9)

    if not monthly_contributions:
        cached_mc = ca.get("monthly_contributions")
        monthly_contributions = [(m, int(c)) for m, c in cached_mc] if cached_mc else list(_DEFAULT_MONTHLY_FLOOR)
        total_contributions = (
            ca.get("contributions") if ca.get("contributions") is not None else sum(c for _, c in monthly_contributions)
        )

    return {
        "username": username,
        "followers": followers if followers is not None else (ca.get("followers") or 0),
        "repositories": repo_count if repo_count is not None else (ca.get("repositories") if ca.get("repositories") is not None else 22),
        "stars": total_stars if total_stars is not None else (ca.get("stars") or 0),
        "commits": total_commits,
        "contributions": int(total_contributions or 0),
        "monthly_contributions": monthly_contributions,
        "pull_requests": total_prs,
        "issues": total_issues,
    }


def fetch_osu_stats(username: str = "Akiisqt", cached_data: Optional[dict] = None) -> Dict[str, Any]:
    """Scrape osu! user stats from the public profile page."""
    ca = cached_data or {}
    fallback = {
        "global_rank": ca.get("global_rank") or 753550,
        "country_rank": ca.get("country_rank") or 130493,
        "pp": ca.get("pp") or 1300.62,
        "accuracy": ca.get("accuracy") or 82.71,
        "play_count": ca.get("play_count") or 4673,
        "level": ca.get("level") or "56.78",
    }

    req = urllib.request.Request(
        f"https://osu.ppy.sh/users/{username}",
        headers={"User-Agent": _BROWSER_UA},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            page = resp.read().decode("utf-8")
            match = re.search(r'data-initial-data="([^"]+)"', page)
            if match:
                data = json.loads(html.unescape(match.group(1)))
                st = data.get("user", {}).get("statistics", {})
                lvl = st.get("level") or {}
                lvl_curr = lvl.get("current") if lvl.get("current") is not None else 56
                lvl_prog = int(lvl.get("progress") if lvl.get("progress") is not None else 78)

                def _stat(key: str, fb_key: str) -> Any:
                    val = st.get(key)
                    return val if val is not None else fallback[fb_key]

                return {
                    "global_rank": _stat("global_rank", "global_rank"),
                    "country_rank": _stat("country_rank", "country_rank"),
                    "pp": _stat("pp", "pp"),
                    "accuracy": _stat("hit_accuracy", "accuracy"),
                    "play_count": _stat("play_count", "play_count"),
                    "level": f"{lvl_curr}.{lvl_prog:02d}",
                }
    except Exception as e:
        print(f"[Warning] osu! stats fetch failed: {e}. Using cached data.", file=sys.stderr)

    return fallback


def fetch_steam_stats(custom_url: str = "akiisqt", cached_data: Optional[dict] = None) -> Dict[str, Any]:
    """Fetch Steam level, owned game count, and top games from XML + HTML profile endpoints."""
    ca = cached_data or {}
    fallback = {
        "level": ca.get("level") or 66,
        "games_count": ca.get("games_count") or 174,
        "top_games": ca.get("top_games") or ["Overwatch®", "Factorio", "Papers, Please", "Counter-Strike 2"],
    }
    headers = {"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"}

    extracted_games: List[Tuple[str, float]] = []
    level = fallback["level"]
    games_count = fallback["games_count"]

    try:
        req_xml = urllib.request.Request(f"https://steamcommunity.com/id/{custom_url}/?xml=1", headers=headers)
        with urllib.request.urlopen(req_xml, timeout=6) as resp:
            tree = ET.fromstring(resp.read())
            for game in tree.findall(".//mostPlayedGame"):
                name = game.findtext("gameName")
                hours_str = game.findtext("hoursOnRecord")
                if name:
                    hours = float(hours_str.replace(",", "")) if hours_str else 0.0
                    extracted_games.append((name.strip(), hours))
    except Exception as e:
        print(f"[Warning] Steam XML fetch failed: {e}", file=sys.stderr)

    try:
        req_html = urllib.request.Request(f"https://steamcommunity.com/id/{custom_url}/", headers=headers)
        with urllib.request.urlopen(req_html, timeout=6) as resp:
            page = resp.read().decode("utf-8")
            lvl_match = re.search(r'friendPlayerLevelNum">(\d+)<', page)
            if lvl_match:
                level = int(lvl_match.group(1))

            games_match = (
                re.search(r"(\d+)\s+games\s+in\s+library", page, re.IGNORECASE)
                or re.search(r'games">[^\d]*(\d+)[^\d]*<', page)
            )
            if games_match:
                games_count = int(games_match.group(1))

            pattern = r'<div class="game_info_details">\s*([\d.]+)\s*hrs on record.*?<div class="game_name"><a[^>]*>([^<]+)</a>'
            for m in re.finditer(pattern, page, re.DOTALL):
                hrs = float(m.group(1))
                gname = m.group(2).strip()
                if not any(g[0].lower() == gname.lower() for g in extracted_games):
                    extracted_games.append((gname, hrs))
    except Exception as e:
        print(f"[Warning] Steam HTML scrape failed: {e}", file=sys.stderr)

    if extracted_games:
        top_games = [g[0] for g in sorted(extracted_games, key=lambda x: x[1], reverse=True)[:3]]
    else:
        top_games = fallback["top_games"]

    return {"level": level, "games_count": games_count, "top_games": top_games}


def fetch_youtube_music_stats(handle: str = "@Akiisqt", cached_data: Optional[dict] = None) -> Dict[str, Any]:
    """Scrape top repeat song and artists from a public YouTube Music channel page."""
    ca = cached_data or {}
    cached_artists = ca.get("artists_hours")
    artists_fallback = (
        [(item[0], int(item[1])) for item in cached_artists]
        if cached_artists
        else list(_DEFAULT_ARTISTS)
    )
    fallback = {
        "artist": ca.get("artist") or "Linkin Park",
        "track": ca.get("track") or "One Step Closer",
        "artists_hours": artists_fallback,
    }

    req = urllib.request.Request(
        f"https://music.youtube.com/{handle}",
        headers={"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            html_text = resp.read().decode("utf-8")

        parsed = None
        for raw_block in re.findall(r"data:\s*'((?:[^'\\]|\\.)*)'", html_text):
            try:
                candidate = json.loads(_decode_ytm_js_string(raw_block))
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(candidate, dict) and "singleColumnBrowseResultsRenderer" in candidate.get("contents", {}):
                parsed = candidate
                break

        if not parsed:
            return fallback

        tabs = parsed.get("contents", {}).get("singleColumnBrowseResultsRenderer", {}).get("tabs", [])
        if not tabs:
            return fallback

        sections = (
            tabs[0].get("tabRenderer", {})
            .get("content", {})
            .get("sectionListRenderer", {})
            .get("contents", [])
        )
        repeat_artists: List[Tuple[str, int]] = []
        repeat_songs: List[Tuple[str, str]] = []

        for sec in sections:
            shelf = sec.get("musicShelfRenderer") or sec.get("musicCarouselShelfRenderer")
            if not shelf:
                continue

            if "musicShelfRenderer" in sec:
                for item in shelf.get("contents", [])[:4]:
                    flex = item.get("musicResponsiveListItemRenderer", {}).get("flexColumns", [])
                    if len(flex) < 2:
                        continue
                    runs0 = flex[0].get("musicResponsiveListItemFlexColumnRenderer", {}).get("text", {}).get("runs", [])
                    runs1 = flex[1].get("musicResponsiveListItemFlexColumnRenderer", {}).get("text", {}).get("runs", [])
                    if runs0 and runs1:
                        repeat_songs.append((runs0[0].get("text", ""), runs1[0].get("text", "")))

            header_runs = (
                shelf.get("header", {})
                .get("musicCarouselShelfBasicHeaderRenderer", {})
                .get("title", {})
                .get("runs", [])
            )
            header = header_runs[0].get("text", "") if header_runs else ""
            if "Artists" in header:
                for item in shelf.get("contents", [])[:5]:
                    renderer = item.get("musicTwoRowItemRenderer", {})
                    title_runs = renderer.get("title", {}).get("runs", [])
                    a_title = title_runs[0].get("text", "") if title_runs else ""
                    sub_text = " ".join(x.get("text", "") for x in renderer.get("subtitle", {}).get("runs", []))
                    hr_match = re.search(r"(\d+)\s*hour", sub_text)
                    hours = int(hr_match.group(1)) if hr_match else 1
                    if a_title:
                        repeat_artists.append((a_title, hours))

        if repeat_artists or repeat_songs:
            top_song = repeat_songs[0] if repeat_songs else (fallback["track"], fallback["artist"])
            return {
                "track": top_song[0] or fallback["track"],
                "artist": top_song[1] or fallback["artist"],
                "artists_hours": repeat_artists or fallback["artists_hours"],
            }
    except Exception as e:
        print(f"[Warning] Live YouTube Music scrape error: {e}. Using fallback data.", file=sys.stderr)

    return fallback
