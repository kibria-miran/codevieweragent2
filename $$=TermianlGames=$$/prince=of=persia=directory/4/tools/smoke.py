#!/usr/bin/env python3
"""End-to-end headless smoke test.

Builds the real game, then drives update/render through every room, a door
transition, a death/respawn, game over and victory.  Any exception or blank
frame fails the run.

Usage:
    python3 tools/smoke.py
"""
from __future__ import annotations

import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SANDGLASS_NO_SAVE", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.settings import SCREEN_HEIGHT, SCREEN_WIDTH  # noqa: E402

RNG = random.Random(20261210)


def frame_is_blank(surface: pygame.Surface) -> bool:
    """Return True when a frame contains no visual variation at all."""
    first = surface.get_at((SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
    for _ in range(200):
        x = RNG.randrange(SCREEN_WIDTH)
        y = RNG.randrange(SCREEN_HEIGHT)
        if surface.get_at((x, y)) != first:
            return False
    return True


def drive(game: Game, frames: int, *, right: bool = True, fight: bool = True) -> None:
    for i in range(frames):
        inp = game.input
        inp.pressed.clear()
        inp.released.clear()
        inp.held = {pygame.K_d} if right else set()
        if i % 52 == 8:
            inp.pressed.add(pygame.K_w)
            inp.held.add(pygame.K_w)
        if fight and i % 21 == 0:
            inp.pressed.add(pygame.K_j)
        if fight and i % 97 == 40:
            inp.pressed.add(pygame.K_l)
        if i % 130 == 60:
            inp.pressed.add(pygame.K_LSHIFT)
        game.update()
        if i % 20 == 0:
            game.render()


def check_frame(game: Game, label: str) -> None:
    game.render()
    if frame_is_blank(game.screen):
        raise AssertionError(f"blank frame: {label}")
    print(f"  render ok: {label}")


def main() -> int:
    pygame.mixer.pre_init(22050, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    game = Game(screen)
    print("game initialised")

    # Title screen animation.
    game.state = "title"
    drive(game, 90, fight=False)
    check_frame(game, "title")

    # Full run through all rooms with the guard rails of god mode.
    game.start_run()
    game.god_mode = True
    for index in range(len(game.rooms)):
        game._enter_room(index)
        game.player.hearts = game.player.max_hearts
        drive(game, 240)
        check_frame(game, f"room {index + 1}: {game.room.name}")
        print(
            f"  room {index + 1}: enemies={len(game.room.enemies)} "
            f"cleared={game.room.cleared} state={game.state}"
        )

    # Door transition from a cleared room.
    game.state = "playing"
    game.victory_seq = 0
    game.death_seq = 0
    game.transition = None
    game._enter_room(0)
    game.room.enemies = []
    game.room.cleared = True
    game.room.door.update(True)
    game.player.spawn_at((game.room.door.rect.centerx, game.room.floor_y))
    game.player.invuln = 0
    for _ in range(5):
        game.update()
    if game.transition is None:
        raise AssertionError("door did not start a transition")
    for _ in range(60):
        game.update()
    if game.room_index != 1:
        raise AssertionError(f"expected room 1 after transition, got {game.room_index}")
    check_frame(game, "after door transition")
    print("door transition ok")

    # Death and respawn: costs time, resets the room, refills hearts.
    game._enter_room(0)
    game.time_left = 120.0
    game.player.hearts = 0
    game.player.invuln = 0
    game.player.start_dying(900)
    for _ in range(260):
        game.update()
    if game.deaths < 1:
        raise AssertionError("death was not counted")
    if game.time_left > 120.0 - 19.0:
        raise AssertionError(f"death penalty wrong: {game.time_left}")
    if game.player.hearts != game.player.max_hearts:
        raise AssertionError("hearts were not restored after respawn")
    check_frame(game, "after respawn")
    print("death/respawn ok")

    # Pause screen.
    game.state = "paused"
    check_frame(game, "pause")
    game.state = "playing"

    # Timer expiration.
    game.time_left = 0.01
    game.update()
    if game.state != "game_over":
        raise AssertionError(f"expected game_over, got {game.state}")
    check_frame(game, "game over")
    print("game over ok")

    # Victory sequence.
    game.state = "playing"
    game._trigger_victory("boss")
    for _ in range(220):
        game.update()
    if game.state != "victory":
        raise AssertionError(f"expected victory, got {game.state}")
    check_frame(game, "victory")
    print("victory ok")

    pygame.quit()
    print("SMOKE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
