#!/usr/bin/env python3
"""Render title and every room headlessly, saving PNGs for visual review.

Usage:
    python3 tools/screenshots.py [out_dir]

Requires SDL dummy drivers; the script sets them itself.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SANDGLASS_NO_SAVE", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.settings import SCREEN_HEIGHT, SCREEN_WIDTH  # noqa: E402


def main() -> int:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "/tmp/opencode"
    os.makedirs(out_dir, exist_ok=True)

    pygame.mixer.pre_init(22050, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    game = Game(screen)

    # Title screen.
    game.state = "title"
    game.title_time = 90
    game.render()
    pygame.image.save(screen, os.path.join(out_dir, "title.png"))
    print("saved title.png")

    # Each room, banner suppressed, a few frames simulated so enemies settle.
    for index, room in enumerate(game.rooms):
        game.state = "playing"
        game._enter_room(index)
        game.banner_timer = 0
        game.player.hearts = game.player.max_hearts
        for _ in range(30):
            game.update()
        game.banner_timer = 0
        game.render()
        name = f"room{index + 1}.png"
        pygame.image.save(screen, os.path.join(out_dir, name))
        print(f"saved {name}  ({room.name})")

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
