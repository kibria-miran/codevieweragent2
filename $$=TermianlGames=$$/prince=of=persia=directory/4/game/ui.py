"""HUD, title, pause, death and victory screens."""
from __future__ import annotations

import math

import pygame

from .settings import (
    BLOOD,
    GOLD,
    GOLD_DARK,
    INK,
    MUTED,
    PAPER,
    SAND,
    SAND_DARK,
    SAND_LIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEAL,
    TIMER,
    WHITE,
)
from .utils import draw_text, get_font, rounded_panel, with_alpha


def fmt_time(seconds: float) -> str:
    seconds = max(0, int(math.ceil(seconds)))
    return f"{seconds // 60}:{seconds % 60:02d}"


def _overlay(surface: pygame.Surface, alpha: int, color=(7, 5, 10)) -> None:
    shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    shade.fill((*color, alpha))
    surface.blit(shade, (0, 0))


def _drop_icon(surface: pygame.Surface, center, size: float, filled: bool, color=None) -> None:
    x, y = center
    pts = []
    for i in range(18):
        t = i / 18 * math.tau
        px = x + math.sin(t) * size * 0.62
        py = y + (1 - math.cos(t)) * size * 0.42 - size * 0.30
        pts.append((px, py))
    color = color or (214, 96, 72)
    if filled:
        pygame.draw.polygon(surface, color, pts)
        pygame.draw.polygon(surface, (255, 228, 176), pts, 1)
        pygame.draw.circle(surface, (255, 178, 128), (int(x - size * 0.16), int(y - size * 0.10)), max(1, int(size * 0.15)))
    else:
        pygame.draw.polygon(surface, (50, 32, 36), pts)
        pygame.draw.polygon(surface, (104, 68, 58), pts, 2)


def draw_hud(surface: pygame.Surface, game) -> None:
    # top bar
    bar = pygame.Surface((SCREEN_WIDTH, 78), pygame.SRCALPHA)
    pygame.draw.rect(bar, (8, 6, 12, 150), bar.get_rect())
    pygame.draw.line(bar, (146, 106, 58, 100), (0, 77), (SCREEN_WIDTH, 77), 1)
    surface.blit(bar, (0, 0))

    p = game.player
    # hearts
    draw_text(surface, "SAND", 13, (204, 174, 132), (34, 14), bold=True, serif=False)
    for i in range(p.max_hearts):
        _drop_icon(surface, (42 + i * 27, 42), 11, i < p.hearts)
    # stamina
    sx, sy, sw = 34, 61, 166
    pygame.draw.rect(surface, (25, 19, 22), (sx, sy, sw, 7))
    pygame.draw.rect(surface, (74, 55, 40), (sx, sy, sw, 7), 1)
    fill = int(sw * (p.stamina / p.max_stamina))
    if fill > 0:
        pygame.draw.rect(surface, (208, 156, 78), (sx, sy, fill, 7))
        pygame.draw.rect(surface, (246, 205, 132), (sx, sy, fill, 2))
    draw_text(surface, "GUARD", 11, (172, 146, 112), (sx + sw + 9, sy - 4), bold=True, serif=False)

    # timer
    low = game.time_left <= 30
    pulse = 0.5 + 0.5 * math.sin(game.frame * 0.22)
    time_col = (240, 116, 92) if low else (244, 224, 182)
    if low:
        halo = pygame.Surface((270, 60), pygame.SRCALPHA)
        pygame.draw.ellipse(halo, (170, 38, 32, int(30 + pulse * 40)), halo.get_rect())
        surface.blit(halo, (SCREEN_WIDTH // 2 - 135, 12), special_flags=pygame.BLEND_RGBA_ADD)
    # hourglass icon
    hx, hy = SCREEN_WIDTH // 2 - 58, 42
    pygame.draw.polygon(surface, (214, 178, 112), [(hx - 9, hy - 14), (hx + 9, hy - 14), (hx + 3, hy), (hx - 3, hy)])
    pygame.draw.polygon(surface, (214, 178, 112), [(hx - 3, hy), (hx + 3, hy), (hx + 9, hy + 14), (hx - 9, hy + 14)])
    sand_fill = int(8 * max(0.0, min(1.0, game.time_left / float(TIMER["start_seconds"]))))
    pygame.draw.polygon(surface, (224, 156, 76), [(hx - 5, hy - 4), (hx + 5, hy - 4), (hx, hy + 2)])
    pygame.draw.polygon(surface, (224, 156, 76), [(hx - 6, hy + 12), (hx + 6, hy + 12), (hx, hy + 12 - sand_fill)])
    draw_text(surface, "THE HOUR", 11, (172, 146, 112), (SCREEN_WIDTH // 2 - 40, 16), bold=True, serif=False)
    draw_text(surface, fmt_time(game.time_left), 32, time_col, (SCREEN_WIDTH // 2 - 33, 30), bold=True)

    # shards and room
    draw_text(surface, f"SHARDS  {game.shards:02d}", 13, (172, 214, 202), (SCREEN_WIDTH - 34, 17), anchor="topright", bold=True, serif=False)
    draw_text(surface, game.room.name, 12, (190, 164, 126), (SCREEN_WIDTH - 34, 42), anchor="topright", serif=False)
    room_num = f"{game.room_index + 1:02d} / {len(game.rooms):02d}"
    draw_text(surface, room_num, 12, (132, 112, 90), (SCREEN_WIDTH - 34, 57), anchor="topright", serif=False)

    # boss bar
    boss = next((e for e in game.room.enemies if e.boss and not e.dead), None)
    if boss is not None:
        w = 500
        x = (SCREEN_WIDTH - w) // 2
        y = 92
        rounded_panel(surface, pygame.Rect(x - 16, y - 14, w + 32, 52), (12, 8, 14, 170), radius=8, border=(116, 82, 48))
        draw_text(surface, "THE VIZIER", 15, (236, 202, 142), (x, y - 8), bold=True, serif=False)
        phase_txt = "PHASE II — UNBOUND" if boss.phase == 2 else "PHASE I — THE HOURGLASS"
        draw_text(surface, phase_txt, 11, (180, 142, 110), (x + w, y - 6), anchor="topright", serif=False)
        pygame.draw.rect(surface, (30, 18, 24), (x, y + 13, w, 10))
        hp_frac = boss.hp / max(1, boss.max_hp)
        col = (176, 62, 56) if boss.phase == 1 else (214, 86, 116)
        pygame.draw.rect(surface, col, (x, y + 13, int(w * hp_frac), 10))
        pygame.draw.rect(surface, (246, 182, 122), (x, y + 13, int(w * hp_frac), 2))
        for i in range(1, boss.max_hp):
            px = x + w * i // boss.max_hp
            pygame.draw.line(surface, (18, 12, 14), (px, y + 13), (px, y + 23), 1)
        draw_text(surface, f"{boss.hp} / {boss.max_hp}", 10, (210, 184, 152), (x + w // 2, y + 25), anchor="midtop", serif=False)


def draw_banner(surface: pygame.Surface, game) -> None:
    if game.banner_timer <= 0:
        return
    total = 190
    remaining = game.banner_timer
    elapsed = total - remaining
    alpha = int(255 * min(1.0, elapsed / 18, remaining / 26))
    panel = pygame.Surface((860, 138), pygame.SRCALPHA)
    pygame.draw.polygon(panel, (9, 7, 12, 190 * alpha // 255), [(0, 20), (860, 20), (830, 88), (30, 88)])
    pygame.draw.line(panel, (176, 132, 70, 170 * alpha // 255), (20, 22), (840, 22), 1)
    pygame.draw.line(panel, (176, 132, 70, 110 * alpha // 255), (40, 90), (820, 90), 1)
    surface.blit(panel, (SCREEN_WIDTH // 2 - 430, 150))
    draw_text(surface, game.banner_name, 38, (248, 218, 158), (SCREEN_WIDTH // 2, 170), anchor="midtop", bold=True, shadow=(5, 4, 9, alpha), outline=(24, 12, 12), alpha=alpha)
    draw_text(surface, game.banner_sub, 17, (206, 184, 150), (SCREEN_WIDTH // 2, 222), anchor="midtop", alpha=alpha)


def draw_hint(surface: pygame.Surface, game) -> None:
    room = game.room
    if room.hint_timer <= 0 or not room.hint:
        return
    alpha = int(255 * min(1.0, room.hint_timer / 40))
    text_w, _ = 0, 0
    draw_text(
        surface,
        room.hint,
        15,
        (222, 200, 164),
        (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 36),
        anchor="midbottom",
        serif=False,
        shadow=(0, 0, 0, 190),
        alpha=alpha,
    )


def draw_toast(surface: pygame.Surface, game) -> None:
    if game.toast_timer <= 0:
        return
    alpha = int(255 * min(1.0, game.toast_timer / 24))
    draw_text(
        surface,
        game.toast,
        21,
        (246, 218, 156),
        (SCREEN_WIDTH // 2, 306),
        anchor="center",
        bold=True,
        outline=(18, 10, 10),
        alpha=alpha,
    )


def draw_debug_header(surface: pygame.Surface, game) -> None:
    draw_text(
        surface,
        "F1 HUD   F2 GOD   F3 NEXT ROOM   F4 HEAL",
        12,
        (150, 255, 190),
        (SCREEN_WIDTH - 22, SCREEN_HEIGHT - 22),
        anchor="bottomright",
        serif=False,
        shadow=(0, 0, 0, 180),
    )


def draw_fade(surface: pygame.Surface, alpha: int) -> None:
    if alpha <= 0:
        return
    shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    shade.fill((5, 4, 8, int(max(0, min(255, alpha)))))
    surface.blit(shade, (0, 0))


# ----------------------------------------------------------------------
def draw_title(surface: pygame.Surface, game) -> None:
    # use the throne room painting as the title backdrop
    bg = game.rooms[-1].bg
    surface.blit(bg, (0, 0))
    _overlay(surface, 158, (4, 3, 8))
    # vignette-ish dark gradient on the left for legibility
    grad = pygame.Surface((780, SCREEN_HEIGHT), pygame.SRCALPHA)
    for x in range(780):
        a = int(135 * (1 - x / 780) ** 1.7)
        pygame.draw.line(grad, (4, 3, 8, a), (x, 0), (x, SCREEN_HEIGHT))
    surface.blit(grad, (0, 0))

    t = game.title_time
    # drifting sand
    for i in range(74):
        sx = (i * 97 + t * (0.42 + (i % 7) * 0.08)) % (SCREEN_WIDTH + 120) - 60
        sy = (i * 167 + math.sin(t * 0.012 + i) * 30) % SCREEN_HEIGHT
        a = 24 + (i % 5) * 12
        pygame.draw.circle(surface, (236, 192, 112, a), (int(sx), int(sy)), 1 + (i % 3 == 0))

    # portrait
    if game.assets.portrait is not None:
        portrait = game.assets.portrait
        img = portrait.copy()
        img.set_alpha(246)
        # soft shadow under the portrait
        shadow = pygame.Surface((300, 40), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 150), shadow.get_rect())
        surface.blit(shadow, (920, 505))
        surface.blit(img, (920, 236))

    draw_text(surface, "A  T A L E  O F  S A N D  A N D  S T E E L", 17, (196, 154, 96), (104, 134), bold=True, serif=False)
    draw_text(surface, "SANDGLASS", 92, (252, 225, 172), (96, 168), bold=True, outline=(42, 24, 18), shadow=(6, 6, 14, 230))
    draw_text(surface, "PRINCE", 146, (242, 198, 118), (90, 245), bold=True, outline=(58, 30, 18), shadow=(7, 8, 16, 235))

    # ornament
    pygame.draw.line(surface, (176, 132, 70), (108, 423), (470, 423), 1)
    for i in range(5):
        x = 150 + i * 70
        pygame.draw.polygon(surface, (206, 158, 86), [(x, 419), (x + 7, 423), (x, 427), (x - 7, 423)], 1)

    draw_text(
        surface,
        "The Vizier has broken the hourglass.",
        19,
        (214, 192, 158),
        (110, 442),
    )
    draw_text(
        surface,
        "Take back the palace, one room at a time.",
        19,
        (214, 192, 158),
        (110, 469),
    )

    pulse = 0.55 + 0.45 * math.sin(t * 0.075)
    draw_text(
        surface,
        "PRESS ENTER TO BEGIN",
        26,
        (255, 226, 158),
        (112, 515),
        bold=True,
        outline=(28, 14, 12),
        alpha=int(150 + pulse * 105),
    )

    # controls strip
    panel = pygame.Rect(92, 566, 1090, 92)
    rounded_panel(surface, panel, (10, 8, 14, 190), radius=10, border=(96, 70, 42))
    controls = [
        ("A / D", "MOVE"),
        ("W", "JUMP"),
        ("SHIFT", "ROLL"),
        ("J", "SLASH"),
        ("L", "THRUST"),
        ("K", "GUARD"),
        ("TAP K", "PARRY"),
        ("M", "MUTE"),
    ]
    col_w = panel.width // len(controls)
    for i, (key, label) in enumerate(controls):
        cx = panel.x + col_w * i + col_w // 2
        draw_text(surface, key, 16, (244, 206, 136), (cx, panel.y + 23), anchor="midtop", bold=True, serif=False)
        draw_text(surface, label, 12, (162, 142, 116), (cx, panel.y + 49), anchor="midtop", serif=False)

    best = game.best.get("best_time") if isinstance(game.best, dict) else None
    if best is not None:
        draw_text(surface, f"FASTEST VICTORY   {fmt_time(best)}", 13, (168, 210, 196), (SCREEN_WIDTH - 34, 30), anchor="topright", serif=False)
    draw_text(surface, "ESC TO LEAVE", 12, (126, 106, 88), (SCREEN_WIDTH - 34, SCREEN_HEIGHT - 24), anchor="bottomright", serif=False)


# ----------------------------------------------------------------------
def _controls_lines() -> list[tuple[str, str]]:
    return [
        ("A / D", "walk"),
        ("W / SPACE", "jump"),
        ("SHIFT", "roll through danger"),
        ("J", "slash"),
        ("L", "thrust (3 guard)"),
        ("K (hold)", "guard — spends guard on hits"),
        ("K (tap)", "parry — tap as the blade falls"),
        ("F1", "developer overlay"),
    ]


def _draw_controls_panel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    rounded_panel(surface, rect, (8, 7, 12, 210), radius=10, border=(92, 68, 42))
    y = rect.y + 18
    for key, label in _controls_lines():
        draw_text(surface, key, 15, (240, 202, 132), (rect.x + 22, y), bold=True, serif=False)
        draw_text(surface, label, 15, (198, 178, 146), (rect.x + 150, y), serif=False)
        y += 24


def draw_pause(surface: pygame.Surface, game) -> None:
    _overlay(surface, 178, (5, 4, 8))
    panel = pygame.Rect(SCREEN_WIDTH // 2 - 330, 108, 660, 512)
    rounded_panel(surface, panel, (14, 11, 18, 232), radius=14, border=(136, 96, 52), border_width=2)
    draw_text(surface, "THE SANDS HOLD STILL", 38, (248, 214, 154), (SCREEN_WIDTH // 2, 138), anchor="midtop", bold=True, outline=(36, 18, 14))
    draw_text(surface, "PAUSED", 16, (196, 166, 128), (SCREEN_WIDTH // 2, 185), anchor="midtop", bold=True, serif=False)
    _draw_controls_panel(surface, pygame.Rect(panel.x + 54, panel.y + 102, panel.width - 108, 226))
    draw_text(surface, "ENTER / ESC   RESUME", 20, (240, 214, 156), (SCREEN_WIDTH // 2, 512), anchor="midtop", bold=True, serif=False)
    draw_text(surface, "Q   ABANDON RUN        M   SOUND", 15, (162, 142, 116), (SCREEN_WIDTH // 2, 548), anchor="midtop", serif=False)
    draw_text(surface, f"ROOMS {game.room_index + 1}/{len(game.rooms)}    KILLS {game.kills}    DEATHS {game.deaths}", 13, (128, 112, 92), (SCREEN_WIDTH // 2, 580), anchor="midtop", serif=False)


def _stats_lines(game) -> list[tuple[str, str]]:
    rooms = f"{game.room_index + 1} / {len(game.rooms)}"
    return [
        ("TIME REMAINING", fmt_time(game.time_left)),
        ("ROOMS REACHED", rooms),
        ("ENEMIES FELLED", str(game.kills)),
        ("DEATHS", str(game.deaths)),
        ("SHARDS CLAIMED", str(game.shards)),
        ("PARRIES / PERFECT", f"{game.player.stats_parries} / {game.player.stats_perfect}"),
        ("RUN TIME", fmt_time(game.elapsed)),
    ]


def draw_game_over(surface: pygame.Surface, game) -> None:
    _overlay(surface, 200, (5, 3, 7))
    panel = pygame.Rect(SCREEN_WIDTH // 2 - 340, 100, 680, 528)
    rounded_panel(surface, panel, (16, 10, 14, 236), radius=14, border=(106, 44, 42), border_width=2)
    draw_text(surface, "THE SANDS RUN OUT", 54, (216, 112, 86), (SCREEN_WIDTH // 2, 128), anchor="midtop", bold=True, outline=(40, 12, 12))
    draw_text(surface, "The hourglass empties. The palace keeps its prince.", 18, (198, 168, 142), (SCREEN_WIDTH // 2, 196), anchor="midtop")
    y = 254
    for key, value in _stats_lines(game):
        draw_text(surface, key, 15, (160, 138, 112), (panel.x + 76, y), serif=False)
        draw_text(surface, value, 16, (240, 212, 158), (panel.right - 76, y), anchor="topright", bold=True, serif=False)
        pygame.draw.line(surface, (66, 44, 38), (panel.x + 76, y + 25), (panel.right - 76, y + 25), 1)
        y += 34
    pulse = 0.55 + 0.45 * math.sin(game.frame * 0.08)
    draw_text(surface, "ENTER / R   RISE AGAIN", 22, (246, 212, 148), (SCREEN_WIDTH // 2, 556), anchor="midtop", bold=True, alpha=int(160 + pulse * 90))
    draw_text(surface, "ESC   TITLE", 14, (140, 118, 96), (SCREEN_WIDTH // 2, 594), anchor="midtop", serif=False)


def draw_victory(surface: pygame.Surface, game) -> None:
    _overlay(surface, 164, (4, 3, 8))
    panel = pygame.Rect(SCREEN_WIDTH // 2 - 350, 86, 700, 550)
    rounded_panel(surface, panel, (13, 11, 14, 232), radius=14, border=(196, 154, 84), border_width=2)
    draw_text(surface, "THE VIZIER FALLS", 56, (252, 218, 144), (SCREEN_WIDTH // 2, 112), anchor="midtop", bold=True, outline=(46, 26, 14))
    draw_text(surface, "The hourglass turns again. The sand is yours.", 18, (210, 190, 156), (SCREEN_WIDTH // 2, 180), anchor="midtop")
    y = 238
    for key, value in _stats_lines(game):
        draw_text(surface, key, 15, (166, 148, 120), (panel.x + 86, y), serif=False)
        draw_text(surface, value, 16, (244, 216, 160), (panel.right - 86, y), anchor="topright", bold=True, serif=False)
        pygame.draw.line(surface, (66, 52, 38), (panel.x + 86, y + 25), (panel.right - 86, y + 25), 1)
        y += 34
    best = game.best.get("best_time") if isinstance(game.best, dict) else None
    if best is not None:
        draw_text(surface, f"FASTEST VICTORY   {fmt_time(best)}", 14, (166, 224, 204), (SCREEN_WIDTH // 2, 505), anchor="midtop", serif=False)
    pulse = 0.55 + 0.45 * math.sin(game.frame * 0.08)
    draw_text(surface, "ENTER   RIDE AGAIN", 22, (248, 216, 148), (SCREEN_WIDTH // 2, 548), anchor="midtop", bold=True, alpha=int(160 + pulse * 90))
    draw_text(surface, "ESC   TITLE", 14, (140, 122, 100), (SCREEN_WIDTH // 2, 588), anchor="midtop", serif=False)
