"""Procedural palace interiors, painted once per room into a static surface."""
from __future__ import annotations

import math
import random

import pygame

from .settings import SCREEN_HEIGHT, SCREEN_WIDTH
from .utils import clamp, lerp, with_alpha

PALETTES = {
    "dusk": {
        "sky_top": (12, 12, 30),
        "sky_bottom": (76, 38, 60),
        "wall": (52, 37, 47),
        "wall_dark": (31, 23, 33),
        "stone": (102, 68, 54),
        "stone_light": (150, 104, 74),
        "trim": (196, 146, 82),
        "cloth": (118, 34, 42),
        "cloth_dark": (70, 23, 32),
        "accent": (235, 181, 92),
        "window": (44, 28, 52),
    },
    "hall": {
        "sky_top": (16, 15, 28),
        "sky_bottom": (44, 34, 45),
        "wall": (47, 39, 48),
        "wall_dark": (24, 20, 30),
        "stone": (91, 71, 60),
        "stone_light": (143, 111, 82),
        "trim": (185, 144, 88),
        "cloth": (99, 36, 46),
        "cloth_dark": (54, 22, 31),
        "accent": (229, 179, 96),
        "window": (32, 28, 46),
    },
    "vault": {
        "sky_top": (12, 18, 20),
        "sky_bottom": (34, 45, 44),
        "wall": (38, 45, 42),
        "wall_dark": (19, 24, 24),
        "stone": (72, 76, 65),
        "stone_light": (116, 116, 94),
        "trim": (142, 128, 84),
        "cloth": (71, 48, 40),
        "cloth_dark": (38, 26, 25),
        "accent": (184, 175, 108),
        "window": (19, 30, 32),
    },
    "treasury": {
        "sky_top": (26, 17, 20),
        "sky_bottom": (67, 45, 38),
        "wall": (67, 49, 38),
        "wall_dark": (35, 26, 25),
        "stone": (118, 82, 55),
        "stone_light": (178, 131, 79),
        "trim": (225, 178, 88),
        "cloth": (118, 57, 33),
        "cloth_dark": (66, 32, 24),
        "accent": (247, 203, 108),
        "window": (53, 35, 34),
    },
    "throne": {
        "sky_top": (18, 10, 24),
        "sky_bottom": (62, 24, 38),
        "wall": (52, 31, 42),
        "wall_dark": (27, 17, 27),
        "stone": (102, 66, 60),
        "stone_light": (158, 107, 84),
        "trim": (220, 158, 76),
        "cloth": (128, 25, 39),
        "cloth_dark": (68, 14, 26),
        "accent": (244, 178, 80),
        "window": (42, 18, 35),
    },
}


def _rect(surface, color, x, y, w, h):
    pygame.draw.rect(surface, color, (int(x), int(y), int(w), int(h)))


def _stone_wall(surface, x, y, w, h, palette, rng, block_w=86, block_h=42):
    _rect(surface, palette["wall"], x, y, w, h)
    rows = int(h // block_h) + 2
    cols = int(w // block_w) + 2
    for row in range(rows):
        offset = (block_w // 2) if row % 2 else 0
        for col in range(-1, cols):
            bx = x + col * block_w + offset
            by = y + row * block_h
            shade = rng.randint(-9, 9)
            colr = tuple(clamp(palette["wall"][i] + shade, 0, 255) for i in range(3))
            pygame.draw.rect(surface, colr, (bx + 1, by + 1, block_w - 2, block_h - 2))
            pygame.draw.line(surface, palette["wall_dark"], (bx, by), (bx + block_w, by), 1)
            pygame.draw.line(surface, (255, 238, 208, 16), (bx + 1, by + 1), (bx + block_w - 2, by + 1))
    # random hairline cracks
    for _ in range(max(3, int(w * h / 90000))):
        cx = x + rng.randint(0, max(1, w))
        cy = y + rng.randint(0, max(1, h))
        pts = [(cx, cy)]
        for _ in range(rng.randint(2, 5)):
            cx += rng.randint(-18, 18)
            cy += rng.randint(6, 18)
            pts.append((cx, cy))
        pygame.draw.lines(surface, (*palette["wall_dark"], 190), False, pts, 1)


def _arch(surface, rect, palette, rng, inner=None, trim_width=5, glow=False):
    x, y, w, h = rect
    inner = inner or palette["window"]
    arch_h = min(h, w)
    body = pygame.Rect(x, y + arch_h // 2, w, h - arch_h // 2)
    top = pygame.Rect(x, y, w, arch_h)
    pygame.draw.rect(surface, inner, body)
    pygame.draw.ellipse(surface, inner, top)
    pygame.draw.rect(surface, palette["stone_light"], (x - trim_width, y + arch_h // 2, trim_width, h - arch_h // 2))
    pygame.draw.rect(surface, palette["stone_light"], (x + w, y + arch_h // 2, trim_width, h - arch_h // 2))
    pygame.draw.arc(surface, palette["stone_light"], top, 0, math.pi, trim_width)
    pygame.draw.arc(surface, palette["trim"], top.inflate(6, 6), 0, math.pi, 2)
    # shadow pooling in the arch
    shadow = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(7):
        a = 18 + i * 3
        pygame.draw.ellipse(shadow, (0, 0, 0, a), (i * 3, i * 3, w - i * 6, arch_h - i * 3))
    surface.blit(shadow, (x, y))
    if glow:
        g = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(g, with_alpha(palette["accent"], 26), g.get_rect())
        surface.blit(g, (x, y))
    # columns either side
    for cx in (x - trim_width - 5, x + w + 1):
        _rect(surface, palette["stone"], cx, y + arch_h // 2, 5, h - arch_h // 2)


def _column(surface, x, floor_y, top_y, palette, rng, width=30, faded=True):
    shadow = pygame.Surface((width + 16, floor_y - top_y + 20), pygame.SRCALPHA)
    body = pygame.Rect(8, 0, width, floor_y - top_y)
    pygame.draw.rect(shadow, (*palette["stone"], 255), body)
    # vertical fluting
    for i in range(4):
        lx = 8 + 3 + i * (width - 6) // 4
        pygame.draw.line(shadow, palette["wall_dark"], (lx, 6), (lx, body.h - 10), 1)
    # capital and base
    pygame.draw.rect(shadow, palette["stone_light"], (2, 0, width + 12, 14))
    pygame.draw.rect(shadow, palette["trim"], (2, 0, width + 12, 3))
    pygame.draw.rect(shadow, palette["stone_light"], (1, body.h - 18, width + 14, 18))
    pygame.draw.rect(shadow, palette["wall_dark"], (1, body.h - 4, width + 14, 4))
    if faded:
        shadow.set_alpha(185)
    surface.blit(shadow, (x - 8, top_y))


def _banner(surface, x, y, w, h, palette, rng=None):
    rng = rng or random
    pts = [(x, y), (x + w, y), (x + w - 4, y + h), (x + w // 2, y + h - 10), (x + 4, y + h)]
    pygame.draw.polygon(surface, palette["cloth"], pts)
    pygame.draw.polygon(surface, palette["cloth_dark"], pts, 3)
    # gold border and emblem
    inner = [(x + 7, y + 8), (x + w - 7, y + 8), (x + w - 10, y + h - 15), (x + w // 2, y + h - 22), (x + 10, y + h - 15)]
    pygame.draw.lines(surface, palette["trim"], True, inner, 2)
    cx = x + w / 2
    cy = y + h * 0.38
    pygame.draw.circle(surface, palette["trim"], (int(cx), int(cy)), max(5, w // 5), 2)
    pygame.draw.circle(surface, palette["cloth_dark"], (int(cx + w // 7), int(cy - 2)), max(4, w // 7))
    # tattered hem
    for i in range(3):
        px = x + w * (0.25 + i * 0.25)
        pygame.draw.line(surface, palette["cloth_dark"], (px, y + h - 5), (px + rng.randint(-5, 5), y + h + rng.randint(0, 9)), 2)
    # soft shading
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(sh, (0, 0, 0, 45), [(x - x, 0), (w * 0.32, 0), (w * 0.18, h), (0, h)])
    surface.blit(sh, (x, y))


def _torch_sconce(surface, x, y, palette):
    pygame.draw.rect(surface, palette["wall_dark"], (x - 3, y, 6, 46))
    pygame.draw.rect(surface, palette["stone_light"], (x - 9, y + 40, 18, 6))
    pygame.draw.polygon(surface, palette["trim"], [(x - 8, y + 40), (x + 8, y + 40), (x + 11, y + 30), (x - 11, y + 30)])
    pygame.draw.rect(surface, palette["wall_dark"], (x - 11, y + 28, 22, 4))


def _floor(surface, y, palette, rng, height=SCREEN_HEIGHT + 40):
    _rect(surface, palette["wall_dark"], 0, y, SCREEN_WIDTH, height - y)
    # big sandstone tiles in shallow perspective
    tile_w = 86
    band_h = 34
    rows = int((height - y) / band_h) + 2
    for row in range(rows):
        by = y + row * band_h
        offset = (tile_w // 2) if row % 2 else 0
        for col in range(-1, SCREEN_WIDTH // tile_w + 2):
            bx = col * tile_w + offset
            shade = rng.randint(-10, 10)
            base = tuple(clamp(palette["stone"][i] + shade + row * 2, 0, 255) for i in range(3))
            pygame.draw.rect(surface, base, (bx, by, tile_w - 2, band_h - 2))
            pygame.draw.line(surface, (255, 233, 195, 26), (bx + 1, by + 1), (bx + tile_w - 4, by + 1))
    # lip of the floor
    pygame.draw.rect(surface, palette["stone_light"], (0, y, SCREEN_WIDTH, 6))
    pygame.draw.rect(surface, palette["trim"], (0, y, SCREEN_WIDTH, 2))
    pygame.draw.rect(surface, palette["wall_dark"], (0, y + 6, SCREEN_WIDTH, 3))
    pygame.draw.line(surface, (255, 240, 200, 55), (0, y + 1), (SCREEN_WIDTH, y + 1))
    # scattered grit
    for _ in range(160):
        gx = rng.randint(0, SCREEN_WIDTH)
        gy = rng.randint(y + 12, height)
        pygame.draw.line(surface, (255, 232, 188, rng.randint(20, 60)), (gx, gy), (gx + rng.randint(1, 6), gy), 1)


def _platform(surface, rect, palette, rng):
    x, y, w, h = rect
    pygame.draw.rect(surface, palette["stone"], rect)
    pygame.draw.rect(surface, palette["stone_light"], (x, y, w, 5))
    pygame.draw.rect(surface, palette["trim"], (x, y, w, 2))
    pygame.draw.rect(surface, palette["wall_dark"], (x, y + h - 5, w, 5))
    for by in range(y + 10, y + h - 4, 12):
        pygame.draw.line(surface, (*palette["wall_dark"], 130), (x + 2, by), (x + w - 2, by), 1)
    for bx in range(x + 24, x + w - 8, 34):
        pygame.draw.line(surface, (*palette["wall_dark"], 120), (bx, y + 6), (bx - 2, y + h - 5), 1)
    # corbels
    for cx in (x + 12, x + w - 30):
        pygame.draw.polygon(
            surface,
            palette["wall_dark"],
            [(cx, y + h), (cx + 18, y + h), (cx + 9, y + h + 16)],
        )
    for _ in range(max(1, w // 90)):
        cx = x + rng.randint(10, max(11, w - 12))
        cy = y + rng.randint(8, max(9, h - 6))
        pygame.draw.lines(surface, with_alpha(palette["wall_dark"], 210), False, [(cx, cy), (cx + 5, cy + 4), (cx + 2, cy + 8)], 1)


def _stars(surface, rng, count=150):
    for _ in range(count):
        x = rng.randrange(SCREEN_WIDTH)
        y = rng.randrange(0, 470)
        c = rng.choice([(255, 244, 214), (220, 216, 255), (255, 218, 160)])
        a = rng.randint(35, 190)
        r = rng.choice([1, 1, 1, 2])
        pygame.draw.circle(surface, with_alpha(c, a), (x, y), r)


def _skyline(surface, palette, rng):
    base_y = 470
    for layer, (alpha, scale) in enumerate(((130, 1.0), (210, 0.72))):
        color = (10, 8, 18, alpha)
        for i in range(-1, 12):
            w = int(rng.randint(60, 130) * scale)
            h = int(rng.randint(70, 190) * scale)
            x = int(i * 130 * scale + rng.randint(-20, 20))
            y = base_y - h
            pygame.draw.rect(surface, color, (x, y, w, h + 80))
            # battlements
            for bx in range(x, x + w, 18):
                pygame.draw.rect(surface, color, (bx, y - 10, 9, 12))
            if layer == 0:
                for wy in range(y + 20, base_y - 10, 26):
                    for wx in range(x + 12, x + w - 8, 24):
                        if rng.random() < 0.38:
                            pygame.draw.rect(surface, (255, 186, 92, 130), (wx, wy, 4, 6))


def _vignette() -> pygame.Surface:
    small = pygame.Surface((160, 90), pygame.SRCALPHA)
    cx, cy = 80, 45
    maxd = math.hypot(cx, cy)
    for y in range(90):
        for x in range(160):
            d = math.hypot(x - cx, y - cy) / maxd
            a = int(clamp((d - 0.34) * 190, 0, 130))
            if a:
                small.set_at((x, y), (4, 3, 7, a))
    return pygame.transform.smoothscale(small, (SCREEN_WIDTH, SCREEN_HEIGHT))


_VIGNETTE: pygame.Surface | None = None


def render_room_background(room: dict) -> pygame.Surface:
    global _VIGNETTE
    if _VIGNETTE is None:
        _VIGNETTE = _vignette()

    theme = room.get("theme", "hall")
    pal = PALETTES.get(theme, PALETTES["hall"])
    rng = random.Random(hash(room.get("id", "room")) & 0xFFFF)
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)

    # Base gradient -----------------------------------------------------
    for y in range(SCREEN_HEIGHT):
        t = y / SCREEN_HEIGHT
        col = tuple(int(lerp(pal["sky_top"][i], pal["sky_bottom"][i], t)) for i in range(3))
        pygame.draw.line(surf, col, (0, y), (SCREEN_WIDTH, y))

    floor_y = int(room.get("floor", 610))

    if theme == "dusk":
        _stars(surf, rng, 210)
        # moon
        mx, my = 1020, 150
        for r in range(78, 0, -1):
            a = int(30 * (1 - r / 78))
            pygame.draw.circle(surf, (255, 238, 190, a), (mx, my), r)
        pygame.draw.circle(surf, (246, 233, 194), (mx, my), 45)
        pygame.draw.circle(surf, (218, 205, 177), (mx - 12, my - 8), 9)
        pygame.draw.circle(surf, (225, 212, 180), (mx + 14, my + 12), 6)
        _skyline(surf, pal, rng)
    elif theme == "vault":
        # barred window high on the back wall
        wx, wy, ww, wh = 540, 90, 200, 210
        pygame.draw.rect(surf, pal["window"], (wx, wy, ww, wh))
        pygame.draw.arc(surf, pal["stone_light"], (wx - 4, wy - 4, ww + 8, 120), 0, math.pi, 5)
        for bx in range(wx + 22, wx + ww, 30):
            pygame.draw.rect(surf, (10, 12, 12), (bx, wy + 12, 5, wh - 20))
        for by in range(wy + 40, wy + wh, 48):
            pygame.draw.rect(surf, (10, 12, 12), (wx + 10, by, ww - 20, 5))
        pygame.draw.rect(surf, (150, 210, 190, 18), (wx + 10, wy + 10, ww - 20, wh - 20))

    # Back wall ---------------------------------------------------------
    wall_top = 150
    _stone_wall(surf, -10, wall_top, SCREEN_WIDTH + 20, floor_y - wall_top, pal, rng)

    # Frieze ------------------------------------------------------------
    pygame.draw.rect(surf, pal["stone"], (0, 100, SCREEN_WIDTH, 54))
    pygame.draw.line(surf, pal["trim"], (0, 102), (SCREEN_WIDTH, 102), 2)
    pygame.draw.line(surf, pal["wall_dark"], (0, 150), (SCREEN_WIDTH, 150), 4)
    for x in range(0, SCREEN_WIDTH, 64):
        pygame.draw.polygon(
            surf,
            pal["trim"],
            [(x + 32, 112), (x + 44, 126), (x + 32, 140), (x + 20, 126)],
            2,
        )
        pygame.draw.circle(surf, pal["trim"], (x + 32, 126), 2)

    # Arches along the back --------------------------------------------
    arch_specs = [(-40, 200, 250, floor_y - 200), (300, 205, 230, floor_y), (640, 195, 260, floor_y), (980, 205, 240, floor_y)]
    for i, (ax, ay, aw, ah) in enumerate(arch_specs):
        _arch(surf, (ax, ay, aw, ah - 18), pal, rng, glow=(theme in ("dusk", "treasury", "throne")))

    # Torch light is dynamic, but bake the sconces.
    for tx in room.get("torches", []):
        _torch_sconce(surf, int(tx), 330, pal)

    # Banners -----------------------------------------------------------
    for i, bx in enumerate(room.get("banners", [])):
        _banner(surf, int(bx) - 34, 155, 68, 220, pal, rng)

    # Columns -----------------------------------------------------------
    for cx in room.get("columns", []):
        _column(surf, int(cx), floor_y, 150, pal, rng, width=26, faded=True)

    # Theme-specific set dressing --------------------------------------
    if theme == "treasury":
        # shelves of offerings
        for sx in (60, 440, 860, 1160):
            pygame.draw.rect(surf, pal["wall_dark"], (sx, 430, 120, 10))
            pygame.draw.rect(surf, pal["stone_light"], (sx, 428, 120, 3))
            for j in range(5):
                gx = sx + 12 + j * 21
                gh = rng.randint(9, 22)
                pygame.draw.ellipse(surf, pal["trim"], (gx, 430 - gh, 14, gh))
                pygame.draw.ellipse(surf, pal["accent"], (gx + 3, 430 - gh + 2, 8, max(2, gh // 3)))
        for _ in range(9):
            gx = rng.randint(20, SCREEN_WIDTH - 20)
            gy = floor_y - rng.randint(0, 5)
            pygame.draw.ellipse(surf, with_alpha(pal["accent"], 65), (gx, gy - 7, 28, 8))
    elif theme == "vault":
        # chains
        for cx in (180, 420, 700, 960, 1190):
            sy = 150
            for j in range(rng.randint(5, 10)):
                pygame.draw.ellipse(surf, (24, 27, 26), (cx - 4, sy + j * 15, 9, 16), 2)
        # puddles
        for px in (250, 600, 890, 1080):
            pygame.draw.ellipse(surf, (28, 50, 48, 90), (px, floor_y + 18, 110, 14))
    elif theme == "throne":
        # giant broken hourglass / sun emblem behind the throne
        cx, cy = 980, 290
        pygame.draw.circle(surf, with_alpha(pal["accent"], 14), (cx, cy), 138)
        pygame.draw.polygon(surf, with_alpha(pal["wall_dark"], 150), [(cx - 90, 190), (cx + 90, 190), (cx + 8, cy), (cx - 8, cy)])
        pygame.draw.polygon(surf, with_alpha(pal["wall_dark"], 150), [(cx - 8, cy), (cx + 8, cy), (cx + 90, 390), (cx - 90, 390)])
        pygame.draw.polygon(surf, with_alpha(pal["accent"], 42), [(cx - 55, 215), (cx + 55, 215), (cx + 4, cy - 8), (cx - 4, cy - 8)])
        pygame.draw.line(surf, pal["trim"], (cx - 100, 190), (cx + 100, 190), 5)
        pygame.draw.line(surf, pal["trim"], (cx - 100, 390), (cx + 100, 390), 5)
        # sand pouring through the broken waist
        for i in range(30):
            sx = cx + rng.randint(-6, 6)
            sy = cy + rng.randint(0, 80)
            pygame.draw.line(surf, with_alpha(pal["accent"], rng.randint(50, 160)), (sx, sy), (sx + rng.randint(-2, 2), sy + rng.randint(4, 12)), 1)
        # carpet
        pygame.draw.polygon(surf, with_alpha(pal["cloth"], 180), [(640, floor_y), (1210, floor_y), (1170, floor_y + 60), (680, floor_y + 60)])
        pygame.draw.polygon(surf, with_alpha(pal["trim"], 110), [(655, floor_y + 3), (1198, floor_y + 3), (1162, floor_y + 54), (692, floor_y + 54)], 2)

    # Floor and platforms ----------------------------------------------
    _floor(surf, floor_y, pal, rng)
    for plat in room.get("platforms", []):
        _platform(surf, pygame.Rect(*plat), pal, rng)

    # Light shafts ------------------------------------------------------
    shafts = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    if theme in ("dusk", "treasury", "throne"):
        for x0, w in ((180, 170), (720, 230), (1080, 140)):
            pygame.draw.polygon(shafts, with_alpha(pal["accent"], 12), [(x0, 150), (x0 + w, 150), (x0 + w + 170, floor_y), (x0 + 70, floor_y)])
    elif theme == "vault":
        pygame.draw.polygon(shafts, (166, 220, 205, 16), [(560, 150), (740, 150), (850, floor_y), (470, floor_y)])
    surf.blit(shafts, (0, 0))

    # Dust motes baked into the wall light
    for _ in range(180):
        x = rng.randint(0, SCREEN_WIDTH)
        y = rng.randint(150, floor_y)
        pygame.draw.circle(surf, (255, 225, 170, rng.randint(14, 60)), (x, y), 1)

    # Vignette + grade --------------------------------------------------
    surf.blit(_VIGNETTE, (0, 0))
    if theme == "throne":
        tint = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        tint.fill((90, 0, 20, 16))
        surf.blit(tint, (0, 0))
    return surf
