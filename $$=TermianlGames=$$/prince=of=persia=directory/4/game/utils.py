"""Small shared helpers: math, text and drawing primitives."""
from __future__ import annotations

import math
from typing import Iterable

import pygame

_FONT_CACHE: dict[tuple[str, int, bool], pygame.font.Font] = {}


def clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def approach(value: float, target: float, delta: float) -> float:
    if value < target:
        return min(value + delta, target)
    return max(value - delta, target)


def sign(value: float) -> int:
    return -1 if value < 0 else (1 if value > 0 else 0)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def get_font(size: int, bold: bool = False, serif: bool = True) -> pygame.font.Font:
    key = ("serif" if serif else "sans", size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    name = "dejavuserif" if serif else "dejavusans"
    path = pygame.font.match_font(name, bold=bold)
    font = pygame.font.Font(path, size)
    font.set_bold(bold)
    _FONT_CACHE[key] = font
    return font


def draw_text(
    surface: pygame.Surface,
    text: str,
    size: int,
    color: tuple[int, int, int],
    pos: tuple[float, float],
    *,
    anchor: str = "topleft",
    bold: bool = False,
    serif: bool = True,
    shadow: tuple[int, int, int, int] | None = (8, 6, 10, 210),
    shadow_offset: tuple[int, int] = (2, 3),
    outline: tuple[int, int, int] | None = None,
    alpha: int = 255,
) -> pygame.Rect:
    font = get_font(size, bold=bold, serif=serif)
    base = font.render(text, True, color)
    if alpha < 255:
        base.set_alpha(alpha)
    rect = base.get_rect(**{anchor: pos})
    if shadow is not None:
        sh = font.render(text, True, shadow[:3])
        sh.set_alpha(shadow[3] * alpha // 255)
        surface.blit(sh, rect.move(*shadow_offset))
    if outline is not None:
        out = font.render(text, True, outline)
        if alpha < 255:
            out.set_alpha(alpha)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            surface.blit(out, rect.move(dx, dy))
    surface.blit(base, rect)
    return rect


def text_size(text: str, size: int, bold: bool = False, serif: bool = True) -> tuple[int, int]:
    font = get_font(size, bold=bold, serif=serif)
    return font.size(text)


def wrap_text(text: str, size: int, max_width: int, bold: bool = False) -> list[str]:
    font = get_font(size, bold=bold)
    words = text.split()
    lines: list[str] = []
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        if font.size(test)[0] <= max_width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def rounded_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int, int],
    *,
    radius: int = 12,
    border: tuple[int, int, int] | None = None,
    border_width: int = 2,
) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, color, panel.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(panel, border, panel.get_rect(), border_width, border_radius=radius)
    surface.blit(panel, rect.topleft)


def vgradient(size: tuple[int, int], top: Iterable[int], bottom: Iterable[int]) -> pygame.Surface:
    w, h = size
    surf = pygame.Surface((1, h))
    top = tuple(top)
    bottom = tuple(bottom)
    for y in range(h):
        t = y / max(1, h - 1)
        surf.set_at((0, y), tuple(int(lerp(top[i], bottom[i], t)) for i in range(3)))
    return pygame.transform.scale(surf, (w, h))


def with_alpha(color: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return color[0], color[1], color[2], alpha


def radial_glow(radius: int, color: tuple[int, int, int], alpha: int = 130) -> pygame.Surface:
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    steps = max(8, radius // 2)
    for i in range(steps, 0, -1):
        t = i / steps
        r = int(radius * t)
        a = int(alpha * (1.0 - t) ** 2.2)
        if a > 0:
            pygame.draw.circle(surf, (*color, a), (radius, radius), r)
    return surf


def draw_diamond(surface: pygame.Surface, color, center, size) -> None:
    x, y = center
    pygame.draw.polygon(surface, color, [(x, y - size), (x + size, y), (x, y + size), (x - size, y)])


def draw_drop(surface: pygame.Surface, color, center, size) -> None:
    """A sand-drop (heart) icon."""
    x, y = center
    pts = []
    for i in range(16):
        t = i / 16 * math.tau
        px = x + math.sin(t) * size * 0.62
        py = y + (1 - math.cos(t)) * size * 0.38 - size * 0.26
        pts.append((px, py))
    pygame.draw.polygon(surface, color, pts)
    pygame.draw.polygon(surface, (255, 238, 196), pts, 1)
