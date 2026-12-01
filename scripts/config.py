"""Configuration constants and GitHub token lookup."""

from __future__ import annotations

import os
from pathlib import Path

WIDTH = 860
HEIGHT = 760

FPS = 15
DURATION_SECONDS = 4
TOTAL_FRAMES = FPS * DURATION_SECONDS

ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = ROOT_DIR / "github_stats.gif"
CACHE_FILE = ROOT_DIR / "cache.json"
PROFILE_FILE = ROOT_DIR / "profile.json"

COLOR_GLASS_WINDOW = (14, 18, 28, 245)
COLOR_GLASS_BOX = (20, 25, 38, 225)
COLOR_GLASS_TITLE = (26, 32, 48, 250)
COLOR_PILL_BG = (24, 32, 48, 220)
COLOR_PILL_BORDER = (59, 130, 246)

COLOR_GREEN = (57, 255, 110)
COLOR_PURPLE = (168, 85, 247)
COLOR_VIOLET = (192, 132, 252)
COLOR_RED = (239, 68, 68)
COLOR_BLUE = (0, 195, 255)
COLOR_GOLD = (250, 204, 21)
COLOR_WHITE = (245, 248, 255)
COLOR_MUTED = (156, 163, 175)

ASCII_CAT = [
    r" /\ _ /\ ",
    r"( =^.^= )",
    r' (")(")',
]

BOTTOM_CHARACTERS = [
    [r"(\_/)", r"(o.o)"],
    [r"/\_/\ ", r"( =^.^=)"],
    [r"  X  ", r" -|:|- "],
    [r"c(..o)", r"( > <)"],
]

TRIANGLE_COUNT = 38
SPARKLE_COUNT = 45


def get_token() -> str:
    """Return the GitHub token from TOKEN env var or .env, prefixed for API auth."""
    token = os.getenv("TOKEN", "").strip()
    if token:
        return "github_" + token

    env_path = ROOT_DIR / ".env"
    if env_path.is_file():
        try:
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    if key.strip() == "TOKEN":
                        return "github_" + val.strip().strip('"').strip("'")
        except OSError:
            pass
    return ""
