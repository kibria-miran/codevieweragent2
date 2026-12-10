"""Room geometry, doors, breakable jars, pickups and spike traps."""
from __future__ import annotations

import math
import random

import pygame

from .background import render_room_background
from .settings import SCREEN_HEIGHT, SCREEN_WIDTH
from .utils import clamp, draw_text, radial_glow, with_alpha

_GLOW_WARM = None
_GLOW_GOLD = None
_GLOW_GREEN = None


def _init_glows():
    global _GLOW_WARM, _GLOW_GOLD, _GLOW_GREEN
    if _GLOW_WARM is None:
        _GLOW_WARM = radial_glow(92, (255, 154, 62), 100)
        _GLOW_GOLD = radial_glow(84, (255, 206, 104), 150)
        _GLOW_GREEN = radial_glow(100, (110, 220, 190), 80)


class SpikeTrap:
    def __init__(self, data: dict, floor_y: int) -> None:
        self.x = int(data["x"])
        self.w = int(data["w"])
        self.y = floor_y
        self.period = int(data.get("period", 150))
        self.extended = int(data.get("extended", 48))
        self.warning = int(data.get("warning", 36))
        self.phase = int(data.get("phase", 0))
        self.height = 34
        self.state = "idle"
        self.extension = 0.0
        self.spike_count = max(4, self.w // 24)
        self._was_up = False

    def update(self, frame: int) -> str | None:
        t = (frame + self.phase) % self.period
        prev = self.state
        if t < self.warning:
            self.state = "warning"
            self.extension = 0.0
        elif t < self.warning + 6:
            self.state = "extended"
            self.extension = (t - self.warning) / 6.0
        elif t < self.warning + self.extended:
            self.state = "extended"
            self.extension = 1.0
        else:
            self.state = "idle"
            self.extension = 0.0
        if self.state == "extended" and prev != "extended":
            return "up"
        return None

    @property
    def damaging(self) -> bool:
        return self.state == "extended" and self.extension > 0.72

    def damage_rect(self) -> pygame.Rect:
        return pygame.Rect(self.x + 6, self.y - int(self.height * self.extension), self.w - 12, int(self.height * self.extension))

    def draw(self, surface: pygame.Surface, frame: int) -> None:
        _init_glows()
        # base plate
        pygame.draw.rect(surface, (42, 38, 34), (self.x, self.y - 6, self.w, 8))
        pygame.draw.rect(surface, (112, 102, 82), (self.x, self.y - 6, self.w, 2))
        if self.state == "warning":
            pulse = (math.sin(frame * 0.45) + 1) * 0.5
            glow = pygame.Surface((self.w + 40, 70), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, with_alpha((196, 54, 42), int(18 + pulse * 28)), glow.get_rect())
            surface.blit(glow, (self.x - 20, self.y - 58))
        if self.extension <= 0:
            for i in range(self.spike_count):
                bx = self.x + 8 + i * (self.w - 16) / max(1, self.spike_count - 1)
                pygame.draw.line(surface, (106, 102, 92), (bx, self.y - 4), (bx, self.y - 7), 2)
            return
        h = self.height * self.extension
        for i in range(self.spike_count):
            bx = self.x + 7 + i * (self.w - 14) / max(1, self.spike_count - 1)
            half = 7
            pygame.draw.polygon(
                surface,
                (150, 150, 142),
                [(bx - half, self.y - 2), (bx + half, self.y - 2), (bx, self.y - h)],
            )
            pygame.draw.polygon(
                surface,
                (227, 223, 202),
                [(bx - half * 0.4, self.y - 3), (bx + 1, self.y - 3), (bx, self.y - h)],
            )
        # dark sand at the roots
        pygame.draw.rect(surface, (33, 29, 27), (self.x, self.y - 5, self.w, 5))


class Jar:
    def __init__(self, data: dict, index: int) -> None:
        self.cx = int(data["x"])
        self.base_y = int(data["y"])
        self.loot = data.get("loot", "health")
        self.index = index
        self.broken = False
        self.rect = pygame.Rect(self.cx - 16, self.base_y - 46, 32, 46)
        self.wobble = random.random() * math.tau

    def draw(self, surface: pygame.Surface, frame: int) -> None:
        if self.broken:
            return
        sway = math.sin(frame * 0.03 + self.wobble) * 0.6
        cx = self.cx + sway
        y = self.base_y
        # shadow
        sh = pygame.Surface((50, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 90), sh.get_rect())
        surface.blit(sh, (cx - 25, y - 7))
        body = pygame.Rect(int(cx - 15), y - 38, 30, 38)
        pygame.draw.ellipse(surface, (154, 96, 55), body)
        pygame.draw.rect(surface, (154, 96, 55), (cx - 15, y - 30, 30, 26))
        pygame.draw.ellipse(surface, (188, 126, 72), (cx - 15, y - 42, 30, 14))
        pygame.draw.ellipse(surface, (89, 54, 38), (cx - 15, y - 45, 30, 10))
        pygame.draw.ellipse(surface, (52, 35, 30), (cx - 11, y - 46, 22, 7))
        pygame.draw.rect(surface, (198, 142, 79), (cx - 10, y - 39, 20, 5))
        pygame.draw.rect(surface, (124, 81, 46), (cx - 17, y - 27, 34, 4))
        pygame.draw.rect(surface, (229, 173, 93), (cx - 17, y - 27, 34, 1))
        # geometric band
        pygame.draw.line(surface, (79, 47, 32), (cx - 12, y - 17), (cx + 12, y - 17), 1)
        for i in range(3):
            pygame.draw.circle(surface, (215, 159, 82), (int(cx - 8 + i * 8), int(y - 24)), 1)
        # highlight
        pygame.draw.arc(surface, (228, 174, 103), (cx - 11, y - 35, 11, 24), 1.1, 2.2, 2)


class Pickup:
    def __init__(self, kind: str, x: float, y: float) -> None:
        self.kind = kind
        self.x = x
        self.y = y
        self.vy = -130.0
        self.grounded = False
        self.phase = random.random() * math.tau
        self.life = 900
        self.taken = False
        self.rect = pygame.Rect(int(x) - 14, int(y) - 14, 28, 28)

    def update(self) -> None:
        self.life -= 1
        self.phase += 0.09
        if not self.grounded:
            self.vy += 420
            self.y += self.vy / 60.0
            if self.vy > 0 and self.y > 592:
                self.y = 592
                self.vy = 0
                self.grounded = True
        self.rect.center = (int(self.x), int(self.y - 10))

    def draw(self, surface: pygame.Surface) -> None:
        _init_glows()
        bob = math.sin(self.phase) * 4 if self.grounded else 0
        x = int(self.x)
        y = int(self.y - 20 + bob)
        color = (214, 84, 62) if self.kind == "health" else (110, 224, 214)
        glow = _GLOW_GOLD if self.kind == "health" else _GLOW_GREEN
        surface.blit(glow, (x - glow.get_width() // 2, y - glow.get_height() // 2), special_flags=pygame.BLEND_RGBA_ADD)
        if self.kind == "health":
            # small red vial
            pygame.draw.rect(surface, (66, 32, 30), (x - 6, y - 11, 12, 4))
            pygame.draw.rect(surface, (223, 205, 164), (x - 3, y - 16, 6, 6))
            pygame.draw.ellipse(surface, color, (x - 8, y - 11, 16, 20))
            pygame.draw.ellipse(surface, (242, 132, 100), (x - 4, y - 8, 8, 11))
            pygame.draw.line(surface, (255, 224, 180), (x - 5, y - 5), (x - 2, y - 8), 1)
        else:
            # hourglass shard
            pygame.draw.polygon(surface, (218, 252, 244), [(x, y - 12), (x + 7, y - 4), (x, y + 12), (x - 7, y - 4)])
            pygame.draw.polygon(surface, (86, 192, 184), [(x, y - 8), (x + 3, y - 3), (x, y + 8), (x - 3, y - 3)])
            pygame.draw.line(surface, (255, 255, 244), (x - 2, y - 8), (x + 1, y - 10), 1)

    def draw_ground_glow(self, surface: pygame.Surface) -> None:
        if self.grounded:
            g = pygame.Surface((60, 18), pygame.SRCALPHA)
            pygame.draw.ellipse(g, (0, 0, 0, 80), g.get_rect())
            surface.blit(g, (self.x - 30, self.y - 8))


class Door:
    def __init__(self, data: dict) -> None:
        self.cx = int(data["x"])
        self.base_y = int(data["y"])
        self.rect = pygame.Rect(self.cx - 48, self.base_y - 170, 96, 170)
        self.open = False
        self.open_anim = 0.0

    def update(self, is_open: bool) -> None:
        if is_open and not self.open:
            self.open = True
        self.open_anim = clamp(self.open_anim + (0.045 if self.open else -0.04), 0.0, 1.0)

    def draw(self, surface: pygame.Surface, frame: int) -> None:
        x, y, w, h = self.rect
        # stone frame
        pygame.draw.rect(surface, (48, 38, 34), (x - 10, y - 12, w + 20, h + 12))
        pygame.draw.rect(surface, (149, 111, 73), (x - 10, y - 12, w + 20, h + 12), 5)
        pygame.draw.rect(surface, (209, 164, 95), (x - 10, y - 12, w + 20, 3))
        # arch top
        pygame.draw.ellipse(surface, (48, 38, 34), (x - 10, y - 30, w + 20, 46))
        pygame.draw.arc(surface, (149, 111, 73), (x - 10, y - 30, w + 20, 46), 0, math.pi, 5)
        # passage
        pygame.draw.rect(surface, (9, 7, 11), (x + 2, y + 4, w - 4, h - 4))
        pygame.draw.ellipse(surface, (9, 7, 11), (x + 2, y - 22, w - 4, 30))
        if self.open_anim > 0.05:
            glow = _GLOW_GOLD
            ga = int(120 * self.open_anim)
            g = glow.copy()
            g.set_alpha(ga)
            surface.blit(g, (self.cx - g.get_width() // 2, y + 20), special_flags=pygame.BLEND_RGBA_ADD)
            pygame.draw.rect(surface, with_alpha((240, 202, 122), int(50 * self.open_anim)), (x + 18, y + 8, w - 36, h - 10))
        # door leaves
        part = int(26 * self.open_anim)
        wood = (74, 44, 33)
        pygame.draw.rect(surface, wood, (x + 3, y + 4, w // 2 - 3 + part, h - 6))
        pygame.draw.rect(surface, wood, (x + w // 2, y + 4, w // 2 - 3 - part, h - 6))
        for side in (0, 1):
            lx = x + 6 if side == 0 else x + w // 2 + 2
            width = w // 2 - 6
            if side == 1:
                lx -= part
                width = w // 2 - 6 - part + 2
            if width > 2:
                pygame.draw.rect(surface, (49, 29, 25), (lx, y + 8, width, h - 12), 2)
                for by in range(y + 24, y + h - 16, 26):
                    pygame.draw.line(surface, (49, 29, 25), (lx, by), (lx + width, by), 1)
        # gold studs
        for sx in (x + 22, x + w - 22):
            for sy in range(y + 30, y + h - 20, 32):
                pygame.draw.circle(surface, (198, 151, 80), (sx, sy), 2)
        # lock rune
        if not self.open:
            pygame.draw.circle(surface, (202, 161, 83), (self.cx, y + h // 2), 11, 2)
            pygame.draw.line(surface, (202, 161, 83), (self.cx, y + h // 2 - 5), (self.cx, y + h // 2 + 5), 2)
            pygame.draw.line(surface, (202, 161, 83), (self.cx - 5, y + h // 2), (self.cx + 5, y + h // 2), 2)
            pygame.draw.line(surface, (119, 92, 65), (x - 2, y + 20), (x + w + 2, y + 62), 2)
            pygame.draw.line(surface, (119, 92, 65), (x - 2, y + 62), (x + w + 2, y + 20), 2)
        if self.open:
            pulse = 0.5 + 0.5 * math.sin(frame * 0.08)
            draw_text(
                surface,
                "WALK THROUGH",
                17,
                (247, 218, 152),
                (self.cx, self.rect.top - 48),
                anchor="center",
                bold=True,
                outline=(12, 8, 8),
                alpha=int(180 + pulse * 70),
            )
            pygame.draw.polygon(
                surface,
                (240, 198, 112),
                [(self.cx, self.rect.top - 30), (self.cx - 9, self.rect.top - 40), (self.cx + 9, self.rect.top - 40)],
            )


class Room:
    def __init__(self, data: dict, index: int) -> None:
        self.data = data
        self.index = index
        self.id = data.get("id", f"room{index}")
        self.name = data.get("name", "UNKNOWN HALL")
        self.subtitle = data.get("subtitle", "")
        self.theme = data.get("theme", "hall")
        self.floor_y = int(data.get("floor", 610))
        self.spawn = tuple(data.get("spawn", (110, self.floor_y)))
        self.hint = data.get("hint", "")
        self.is_boss = bool(data.get("boss", False))
        self.solids: list[pygame.Rect] = [pygame.Rect(0, self.floor_y, SCREEN_WIDTH, SCREEN_HEIGHT - self.floor_y + 200)]
        for p in data.get("platforms", []):
            self.solids.append(pygame.Rect(*p))
        self.spikes = [SpikeTrap(s, self.floor_y) for s in data.get("spikes", [])]
        self.jars = [Jar(j, i) for i, j in enumerate(data.get("jars", []))]
        self.pickups: list[Pickup] = []
        self.door = Door(data.get("door", {"x": 1214, "y": self.floor_y}))
        self.enemies: list = []  # filled by Game
        self.frame = 0
        self.cleared = not data.get("enemies")
        self.clear_banner_timer = 0
        self.hint_timer = 420
        self.bg = render_room_background(data)
        self._init_ambient()

    def _init_ambient(self) -> None:
        rng = random.Random(hash(self.id) & 0xFFFF)
        self.motes = [
            {
                "x": rng.uniform(0, SCREEN_WIDTH),
                "y": rng.uniform(160, self.floor_y - 20),
                "v": rng.uniform(6, 20),
                "phase": rng.uniform(0, math.tau),
                "size": rng.choice((1, 1, 1, 2)),
                "a": rng.randint(25, 80),
            }
            for _ in range(58)
        ]

    # ------------------------------------------------------------------
    def reset(self) -> None:
        self.frame = 0
        self.pickups.clear()
        self.door = Door(self.data.get("door", {"x": 1214, "y": self.floor_y}))
        self.spikes = [SpikeTrap(s, self.floor_y) for s in self.data.get("spikes", [])]
        self.jars = [Jar(j, i) for i, j in enumerate(self.data.get("jars", []))]
        self.cleared = not self.data.get("enemies")
        self.clear_banner_timer = 0
        self.hint_timer = 360

    def update(self, frame: int, audio) -> None:
        self.frame = frame
        for spike in self.spikes:
            ev = spike.update(frame)
            if ev == "up":
                # only audible when reasonably close to the player
                pass
        for pickup in self.pickups:
            pickup.update()
        self.pickups = [p for p in self.pickups if p.life > 0 and not p.taken]
        if self.clear_banner_timer > 0:
            self.clear_banner_timer -= 1
        if self.hint_timer > 0:
            self.hint_timer -= 1
        self.door.update(self.cleared)
        alive = [e for e in self.enemies if not e.dead]
        if not alive and not self.cleared:
            self.cleared = True
            self.clear_banner_timer = 180
            audio.play("door")

    def break_jar(self, jar: Jar) -> Pickup | None:
        if jar.broken:
            return None
        jar.broken = True
        p = Pickup(jar.loot, jar.cx, jar.base_y - 60)
        self.pickups.append(p)
        return p

    def collect_pickups(self, player) -> list[Pickup]:
        got = []
        pcx = player.rect.centerx
        pcy = player.rect.centery
        for p in self.pickups:
            if p.taken:
                continue
            if abs(pcx - p.x) < 42 and abs(pcy - p.rect.centery) < 62:
                p.taken = True
                got.append(p)
        self.pickups = [p for p in self.pickups if not p.taken]
        return got

    def door_triggered(self, player) -> bool:
        if not self.cleared or not self.door.open:
            return False
        return self.door.rect.colliderect(player.rect.inflate(20, 10))

    # ------------------------------------------------------------------
    def draw_background(self, surface: pygame.Surface, offset=(0, 0)) -> None:
        ox, oy = offset
        surface.blit(self.bg, (ox, oy))
        # ambient motes
        for m in self.motes:
            x = m["x"] + math.sin(self.frame * 0.006 + m["phase"]) * 16 + ox
            y = (m["y"] - (self.frame * m["v"] / 60.0) % 420) + oy
            pygame.draw.circle(surface, (255, 224, 166, m["a"]), (int(x), int(y)), m["size"])
        self._draw_torches(surface, offset)

    def _draw_torches(self, surface: pygame.Surface, offset) -> None:
        _init_glows()
        ox, oy = offset
        for i, tx in enumerate(self.data.get("torches", [])):
            x = int(tx) + ox
            y = 328 + oy
            flick = math.sin(self.frame * 0.19 + i * 1.7) * 0.5 + math.sin(self.frame * 0.41 + i) * 0.25
            # warm pool of light
            glow = _GLOW_WARM
            if self.theme in ("vault",):
                glow = _GLOW_GREEN
            ga = int(54 + flick * 9)
            g = glow.copy()
            g.set_alpha(ga)
            surface.blit(g, (x - g.get_width() // 2, y - 20 - g.get_height() // 2))
            # flame
            for layer, (col, width, height) in enumerate(
                (
                    ((178, 52, 24), 13, 31),
                    ((238, 112, 30), 9, 25),
                    ((255, 196, 84), 6, 17),
                    ((255, 244, 196), 3, 9),
                )
            ):
                sway = math.sin(self.frame * 0.22 + i * 2.0 + layer) * (3.5 - layer * 0.5)
                pts = [
                    (x - width, y + 9),
                    (x - width * 0.9 + sway, y - 3),
                    (x - width * 0.35 + sway * 1.5, y - height * 0.55),
                    (x + sway * 1.8, y - height + flick * 4),
                    (x + width * 0.45 + sway * 1.4, y - height * 0.5),
                    (x + width + sway * 0.7, y - 2),
                    (x + width * 0.75, y + 9),
                ]
                pygame.draw.polygon(surface, col, pts)
            # ember
            ey = y - 40 - (self.frame * 1.7 + i * 30) % 40
            ex = x + math.sin(self.frame * 0.1 + i) * 8
            pygame.draw.circle(surface, (255, 190, 90), (int(ex), int(ey)), 1)

    def draw_props(self, surface: pygame.Surface, offset=(0, 0)) -> None:
        ox, oy = offset
        for spike in self.spikes:
            spike.draw(surface, self.frame)
            # spikes are already in screen coordinates; apply offset if needed
            if offset != (0, 0):
                pass
        self._draw_offset_issue = False
