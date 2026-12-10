"""Cheap particles, screen shake, flashes and floating combat text."""
from __future__ import annotations

import math
import random

import pygame

from .utils import clamp, draw_text, with_alpha

_RNG = random.Random(1989)


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "gravity", "drag", "kind", "fade", "angle")

    def __init__(self, x, y, vx, vy, life, size, color, gravity=0.0, drag=0.99, kind="circle", fade=True):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.size = size
        self.color = color
        self.gravity = gravity
        self.drag = drag
        self.kind = kind
        self.fade = fade
        self.angle = _RNG.uniform(0, math.tau)


class FloatingText:
    __slots__ = ("x", "y", "vy", "life", "max_life", "text", "color", "size")

    def __init__(self, x, y, text, color, size=22):
        self.x = x
        self.y = y
        self.vy = -0.55
        self.life = 54
        self.max_life = 54
        self.text = text
        self.color = color
        self.size = size


class FX:
    def __init__(self) -> None:
        self.particles: list[Particle] = []
        self.texts: list[FloatingText] = []
        self.shake = 0.0
        self.flash_color = (255, 240, 210)
        self.flash_alpha = 0.0
        self.flash_decay = 18.0
        self.tint_color = (255, 240, 210)
        self.tint_alpha = 0.0
        self.hitstop = 0
        self.time_scale_hint = 0

    # ------------------------------------------------------------------
    def reset(self) -> None:
        self.particles.clear()
        self.texts.clear()
        self.shake = 0.0
        self.flash_alpha = 0.0
        self.tint_alpha = 0.0
        self.hitstop = 0

    def add_shake(self, amount: float) -> None:
        self.shake = max(self.shake, amount)

    def flash(self, color: tuple[int, int, int], alpha: float = 140.0, decay: float = 16.0) -> None:
        if alpha >= self.flash_alpha:
            self.flash_color = color
            self.flash_alpha = alpha
            self.flash_decay = decay

    def tint(self, color: tuple[int, int, int], alpha: float) -> None:
        self.tint_color = color
        self.tint_alpha = max(self.tint_alpha, alpha)

    # ------------------------------------------------------------------
    def dust(self, x: float, y: float, count: int = 7, color=(196, 164, 110)) -> None:
        for _ in range(count):
            self.particles.append(
                Particle(
                    x + _RNG.uniform(-8, 8),
                    y - _RNG.uniform(0, 4),
                    _RNG.uniform(-60, 60),
                    _RNG.uniform(-90, -18),
                    _RNG.randint(16, 30),
                    _RNG.uniform(1.4, 3.2),
                    color,
                    gravity=120.0,
                    drag=0.94,
                )
            )

    def sand(self, x: float, y: float, count: int = 10, color=(226, 174, 84)) -> None:
        for _ in range(count):
            self.particles.append(
                Particle(
                    x + _RNG.uniform(-10, 10),
                    y + _RNG.uniform(-14, 10),
                    _RNG.uniform(-150, 150),
                    _RNG.uniform(-180, -30),
                    _RNG.randint(18, 38),
                    _RNG.uniform(1.6, 4.0),
                    color,
                    gravity=340.0,
                    drag=0.965,
                )
            )

    def sparks(self, x: float, y: float, count: int = 12, color=(255, 224, 140), speed: float = 320) -> None:
        for _ in range(count):
            a = _RNG.uniform(0, math.tau)
            v = _RNG.uniform(speed * 0.25, speed)
            self.particles.append(
                Particle(
                    x,
                    y,
                    math.cos(a) * v,
                    math.sin(a) * v,
                    _RNG.randint(9, 22),
                    _RNG.uniform(1.0, 2.4),
                    color,
                    gravity=180.0,
                    drag=0.90,
                    kind="spark",
                )
            )

    def ring(self, x: float, y: float, color=(255, 240, 190), radius: float = 10, growth: float = 5, life: int = 20) -> None:
        p = Particle(x, y, 0, 0, life, radius, color, kind="ring")
        p.gravity = growth
        self.particles.append(p)

    def text(self, x: float, y: float, text: str, color=(255, 226, 150), size: int = 22) -> None:
        self.texts.append(FloatingText(x, y, text, color, size))

    # ------------------------------------------------------------------
    def update(self) -> None:
        live: list[Particle] = []
        for p in self.particles:
            p.life -= 1
            if p.life <= 0:
                continue
            p.vy += p.gravity
            p.vx *= p.drag
            p.vy *= p.drag
            p.x += p.vx / 60.0
            p.y += p.vy / 60.0
            if p.kind == "ring":
                p.size += p.gravity / 2.4
            live.append(p)
        self.particles = live

        texts: list[FloatingText] = []
        for t in self.texts:
            t.life -= 1
            if t.life > 0:
                t.y += t.vy
                t.vy *= 0.97
                texts.append(t)
        self.texts = texts

        self.shake *= 0.86
        if self.shake < 0.15:
            self.shake = 0.0
        self.flash_alpha = max(0.0, self.flash_alpha - self.flash_decay)
        self.tint_alpha = max(0.0, self.tint_alpha - 7.0)
        if self.hitstop > 0:
            self.hitstop -= 1

    def draw(self, surface: pygame.Surface) -> None:
        for p in self.particles:
            t = p.life / p.max_life
            alpha = int(255 * t) if p.fade else 255
            if p.kind == "ring":
                width = max(1, int(3 * t))
                try:
                    pygame.draw.circle(
                        surface,
                        with_alpha(p.color, alpha),
                        (int(p.x), int(p.y)),
                        int(p.size),
                        width,
                    )
                except (TypeError, ValueError):
                    pass
            elif p.kind == "spark":
                ex = p.x - p.vx * 0.02
                ey = p.y - p.vy * 0.02
                pygame.draw.line(
                    surface,
                    with_alpha(p.color, alpha),
                    (int(p.x), int(p.y)),
                    (int(ex), int(ey)),
                    max(1, int(p.size * 0.8)),
                )
            else:
                pygame.draw.circle(
                    surface,
                    with_alpha(p.color, alpha),
                    (int(p.x), int(p.y)),
                    max(1, int(p.size * (0.35 + 0.65 * t))),
                )

        for t in self.texts:
            a = int(255 * (t.life / t.max_life))
            draw_text(
                surface,
                t.text,
                t.size,
                t.color,
                (t.x, t.y),
                anchor="center",
                bold=True,
                shadow=(0, 0, 0, min(180, a)),
                outline=(10, 6, 8),
                alpha=a,
            )

    def shake_offset(self) -> tuple[int, int]:
        if self.shake <= 0:
            return 0, 0
        x = _RNG.uniform(-self.shake, self.shake)
        y = _RNG.uniform(-self.shake * 0.7, self.shake * 0.7)
        return int(x), int(y)
