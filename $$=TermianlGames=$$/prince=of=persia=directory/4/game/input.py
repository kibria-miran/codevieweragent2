"""Frame input snapshot with pressed / held / released queries."""
from __future__ import annotations

import pygame

LEFT = (pygame.K_a, pygame.K_LEFT)
RIGHT = (pygame.K_d, pygame.K_RIGHT)
JUMP = (pygame.K_w, pygame.K_SPACE, pygame.K_UP)
ROLL = (pygame.K_LSHIFT, pygame.K_RSHIFT)
SLASH = (pygame.K_j,)
THRUST = (pygame.K_l,)
GUARD = (pygame.K_k,)


class Input:
    def __init__(self) -> None:
        self.pressed: set[int] = set()
        self.released: set[int] = set()
        self.held: set[int] = set()

    def begin_frame(self) -> None:
        self.pressed.clear()
        self.released.clear()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key not in self.held:
                self.pressed.add(event.key)
            self.held.add(event.key)
        elif event.type == pygame.KEYUP:
            self.held.discard(event.key)
            self.released.add(event.key)

    def any_pressed(self, keys) -> bool:
        return any(k in self.pressed for k in keys)

    def any_held(self, keys) -> bool:
        return any(k in self.held for k in keys)

    def any_released(self, keys) -> bool:
        return any(k in self.released for k in keys)
