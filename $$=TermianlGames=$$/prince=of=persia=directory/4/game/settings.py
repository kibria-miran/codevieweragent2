"""Central configuration and constants for Sandglass Prince."""
from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SPRITE_DIR = BASE_DIR / "assets" / "sprites"

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
FIXED_DT = 1.0 / FPS
MAX_FRAME_DT = 0.08
TITLE = "Sandglass Prince"

# Palette ------------------------------------------------------------------
INK = (18, 13, 18)
NIGHT = (20, 16, 32)
SAND = (224, 184, 108)
SAND_LIGHT = (248, 219, 155)
SAND_DARK = (134, 93, 45)
GOLD = (232, 190, 92)
GOLD_DARK = (126, 86, 34)
BLOOD = (176, 48, 43)
BLOOD_DARK = (91, 24, 27)
TEAL = (91, 208, 199)
WHITE = (247, 240, 220)
PAPER = (236, 222, 190)
MUTED = (168, 150, 126)
SHADOW = (10, 7, 12)

UI_FONT = "dejavuserif"
UI_FONT_SANS = "dejavusans"

with open(DATA_DIR / "config.json", "r", encoding="utf-8") as fh:
    CONFIG = json.load(fh)

with open(DATA_DIR / "level.json", "r", encoding="utf-8") as fh:
    LEVEL = json.load(fh)

PLAYER = CONFIG["player"]
TIMER = CONFIG["timer"]
ENEMIES = CONFIG["enemies"]
ATTACKS = CONFIG["attacks"]

ROOMS = LEVEL["rooms"]
