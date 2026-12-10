#!/usr/bin/env python3
"""Sandglass Prince — entry point.

Run:
    python3 main.py

Controls
    A / D or arrows   walk
    W / Space         jump
    Shift             roll (invulnerable)
    J                 slash
    L                 thrust
    K                 hold to guard, tap to parry
    Esc               pause
    F1                debug overlay
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
except ImportError:
    print("Pygame is required.  Install it with:  python3 -m pip install pygame", file=sys.stderr)
    raise

from game.game import Game
from game.settings import FPS, SCREEN_HEIGHT, SCREEN_WIDTH, TITLE


def _make_icon() -> pygame.Surface:
    icon = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.polygon(icon, (226, 184, 104), [(14, 8), (50, 8), (36, 32), (28, 32)])
    pygame.draw.polygon(icon, (226, 184, 104), [(28, 32), (36, 32), (50, 56), (14, 56)])
    pygame.draw.polygon(icon, (242, 160, 74), [(22, 14), (42, 14), (34, 28), (30, 28)])
    pygame.draw.polygon(icon, (242, 160, 74), [(22, 50), (42, 50), (34, 37), (30, 37)])
    pygame.draw.line(icon, (255, 240, 194), (16, 8), (48, 8), 2)
    pygame.draw.line(icon, (255, 240, 194), (16, 56), (48, 56), 2)
    return icon


def main() -> int:
    pygame.mixer.pre_init(22050, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption(TITLE)
    try:
        pygame.display.set_icon(_make_icon())
    except pygame.error:
        pass
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.mouse.set_visible(False)

    game = Game(screen)
    try:
        game.run()
    except KeyboardInterrupt:
        pass
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
