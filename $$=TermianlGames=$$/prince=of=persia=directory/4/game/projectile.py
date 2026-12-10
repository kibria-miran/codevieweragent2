"""Arrows and sand waves."""
from __future__ import annotations

import math

import pygame

from .utils import with_alpha


class Projectile:
    def __init__(self, kind: str, x: float, y: float, vx: float, vy: float, attack_def: dict) -> None:
        self.kind = kind
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.attack_def = attack_def
        self.damage = int(attack_def.get("damage", 1))
        self.w = int(attack_def.get("projectile", {}).get("width", 26))
        self.h = int(attack_def.get("projectile", {}).get("height", 8))
        self.life = 220
        self.dead = False
        self.phase = 0.0
        self.trail: list[tuple[float, float]] = []

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - self.w / 2), int(self.y - self.h / 2), self.w, self.h)

    def update(self, room) -> None:
        self.life -= 1
        self.phase += 0.25
        if self.life <= 0:
            self.dead = True
            return
        self.trail.append((self.x, self.y))
        if len(self.trail) > 6:
            self.trail.pop(0)
        self.x += self.vx / 60.0
        self.y += self.vy / 60.0
        if self.x < -60 or self.x > 1340 or self.y < -80 or self.y > 900:
            self.dead = True
            return
        r = self.rect
        for solid in room.solids:
            if r.colliderect(solid):
                self.dead = True
                return

    def draw(self, surface: pygame.Surface) -> None:
        if self.kind == "sand":
            for i, (tx, ty) in enumerate(self.trail):
                a = int(70 * (i + 1) / len(self.trail))
                pygame.draw.circle(surface, with_alpha((222, 174, 88), a), (int(tx), int(ty)), max(2, self.h // 3 - i * 2))
            r = 72
            glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            for i in range(4, 0, -1):
                pygame.draw.circle(glow, (238, 184, 92, 18), (r, r), int(self.w * 0.7 + i * 6))
            surface.blit(glow, (int(self.x) - r, int(self.y) - r), special_flags=pygame.BLEND_RGBA_ADD)
            for i in range(7):
                a = self.phase + i * math.tau / 7
                px = self.x + math.cos(a) * self.w * 0.42
                py = self.y + math.sin(a * 1.3) * self.h * 0.34
                pygame.draw.circle(surface, (222, 178, 98), (int(px), int(py)), 4)
            pygame.draw.circle(surface, (244, 210, 132), (int(self.x), int(self.y)), 9)
        else:
            # arrow
            direction = 1 if self.vx >= 0 else -1
            tip = (self.x + direction * self.w / 2, self.y)
            tail = (self.x - direction * self.w / 2, self.y)
            pygame.draw.line(surface, (216, 196, 158), (int(tail[0]), int(tail[1])), (int(tip[0]), int(tip[1])), 2)
            pygame.draw.polygon(
                surface,
                (235, 228, 200),
                [tip, (tip[0] - direction * 7, tip[1] - 4), (tip[0] - direction * 7, tip[1] + 4)],
            )
            pygame.draw.line(surface, (154, 58, 44), (int(tail[0]), int(tail[1]) - 3), (int(tail[0]), int(tail[1]) + 3), 2)
            pygame.draw.line(surface, (196, 156, 92), (int(tail[0]) - direction * 4, int(tail[1])), (int(tip[0]), int(tip[1])), 1)
