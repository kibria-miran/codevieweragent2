"""Data-driven enemy state machine: guards, swordsmen, archers and the Vizier."""
from __future__ import annotations

import math
import random

import pygame

from .assets import Animator, AssetStore
from .projectile import Projectile
from .settings import ATTACKS, ENEMIES, PLAYER
from .utils import approach, clamp, sign, with_alpha


class Enemy:
    def __init__(
        self,
        kind: str,
        spawn_x: float,
        floor_y: float,
        patrol: list[float] | None,
        assets: AssetStore,
        audio,
        fx,
        seed: int = 0,
    ) -> None:
        self.kind = kind
        self.cfg = ENEMIES[kind]
        self.audio = audio
        self.fx = fx
        self.boss = bool(self.cfg.get("boss", False))
        self.scale = float(self.cfg.get("scale", 1.0))
        self.clips = assets.character(148.0 * self.scale, tuple(self.cfg.get("tint", (255, 255, 255))))
        self.anim = Animator(self.clips)
        self.w = 58 if self.boss else 42
        self.h = 112 if self.boss else 96
        self.x = spawn_x - self.w / 2
        self.y = floor_y - self.h
        self.vx = 0.0
        self.vy = 0.0
        self.facing = -1
        self.grounded = False
        self.patrol = (float(patrol[0]), float(patrol[1])) if patrol else (spawn_x - 40, spawn_x + 40)
        self.patrol_dir = 1 if (not patrol or patrol[1] >= spawn_x) else -1
        self.patrol_wait = 0
        self.state = "idle"
        self.state_timer = 0
        self.cd = 24
        self.alert_fired = False
        self.max_hp = int(self.cfg["hp"])
        self.hp = self.max_hp
        self.dead = False
        self.removed = False
        self.death_timer = 0
        self.attack_id: str | None = None
        self.attack: dict | None = None
        self.attack_frame = 0
        self.hit_flags: set[int] = set()
        self.flash_timer = 0
        self.telegraph_fired = False
        self.last_attack: str | None = None
        self.rng = random.Random((seed + 1) * 7919 + sum(ord(c) for c in kind))
        self.phase = 1
        self.cooldown_max = int(self.cfg.get("cooldown", 48))
        self.last_player = (spawn_x, floor_y - 80)
        self.ranged = bool(self.cfg.get("ranged", False))
        self.aura_phase = self.rng.random() * math.tau
        self.stun_timer = 0
        self.anim.play("idle")

    # ------------------------------------------------------------------
    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    @property
    def centerx(self) -> float:
        return self.x + self.w / 2

    @property
    def feet_y(self) -> float:
        return self.y + self.h

    @property
    def alive(self) -> bool:
        return not self.dead

    def change_state(self, state: str) -> None:
        if state == self.state:
            return
        self.state = state
        self.state_timer = 0

    def speed(self) -> float:
        if self.boss and self.phase == 2:
            return float(self.cfg.get("phase2_speed", self.cfg["speed"]))
        return float(self.cfg["speed"])

    # ------------------------------------------------------------------
    def update(self, room, player, projectiles: list[Projectile]) -> None:
        self.state_timer += 1
        self.anim.tick()
        if self.flash_timer > 0:
            self.flash_timer -= 1
        if self.cd > 0:
            self.cd -= 1
        self.last_player = (player.centerx, player.rect.centery)

        if self.dead:
            self.death_timer -= 1
            self.vx *= 0.90
            self._physics(room)
            self.anim.play("die")
            if self.death_timer <= 0:
                self.removed = True
            return

        dist = abs(player.centerx - self.centerx)
        dy = abs(player.rect.centery - self.rect.centery)
        seen = dist < float(self.cfg["vision"]) and dy < 170 and player.action != "dying"

        if self.state == "hurt":
            self.vx *= 0.90
            self._physics(room)
            self.anim.play("hurt")
            if self.state_timer >= self.stun_timer:
                self.change_state("approach")
            return
        if self.state == "stunned":
            self.vx *= 0.88
            self._physics(room)
            self._face(player)
            self.anim.play("idle")
            if self.state_timer >= self.stun_timer:
                self.anim.play("idle", restart=True)
                self.change_state("approach")
            return
        if self.state in ("windup", "active", "recovery"):
            self._update_attack(room, player, projectiles)
            return

        if self.state in ("idle", "patrol"):
            if seen:
                self._alert()
            else:
                self._patrol(room)
        elif self.state == "alert":
            self._face(player)
            self.vx = approach(self.vx, 0, 900 / 60.0)
            self._physics(room)
            self.anim.play("idle")
            if self.state_timer >= int(self.cfg["alert_frames"]):
                self.change_state("approach")
        elif self.state == "approach":
            self._approach(room, player, seen)

    def _alert(self) -> None:
        self.change_state("alert")
        self.alert_fired = False
        if not self.alert_fired:
            self.alert_fired = True
            self.audio.play("alert", 0.5 if not self.boss else 0.8)
            if self.boss:
                self.audio.play("boss_roar", 0.7)
                self.fx.add_shake(5)

    def _patrol(self, room) -> None:
        self.anim.play("run" if abs(self.vx) > 10 else "idle")
        if self.patrol[1] - self.patrol[0] < 30:
            self.vx = approach(self.vx, 0, 900 / 60.0)
            self._physics(room)
            return
        if self.patrol_wait > 0:
            self.patrol_wait -= 1
            self.vx = approach(self.vx, 0, 900 / 60.0)
            self._physics(room)
            return
        target_dir = self.patrol_dir
        if self.centerx > self.patrol[1] - 14:
            target_dir = -1
            self.patrol_dir = -1
        elif self.centerx < self.patrol[0] + 14:
            target_dir = 1
            self.patrol_dir = 1
        self.facing = target_dir
        self.vx = approach(self.vx, target_dir * float(self.cfg["patrol_speed"]), 700 / 60.0)
        self._physics(room)

    def _approach(self, room, player, seen: bool) -> None:
        self._face(player)
        dist = abs(player.centerx - self.centerx)
        ideal = float(self.cfg["ideal_range"])
        speed = self.speed()
        if not seen and self.state_timer > 190:
            self._patrol(room)
            return

        vertical_ok = abs(player.rect.centery - self.rect.centery) < 100
        target = 0.0
        if self.ranged:
            if dist < ideal * 0.62:
                target = -self.facing * speed
            elif dist > ideal * 1.22:
                target = self.facing * speed
        else:
            if dist > ideal:
                target = self.facing * speed
            elif dist < ideal * 0.55:
                target = -self.facing * speed * 0.65

        if self.cd <= 0 and vertical_ok and dist <= ideal * 1.35 and dist >= ideal * 0.35:
            self._start_attack(player)
            return

        if abs(target) < 1:
            self.vx = approach(self.vx, 0, 1100 / 60.0)
        else:
            self.vx = approach(self.vx, target, 1000 / 60.0)
        self._physics(room)
        self.anim.play("run" if abs(self.vx) > 14 else "idle")

    def _face(self, player) -> None:
        d = player.centerx - self.centerx
        if abs(d) > 4:
            self.facing = sign(d)

    # ------------------------------------------------------------------
    def _choose_attack(self) -> str:
        ids = list(self.cfg["attacks"])
        if self.boss and self.phase == 2:
            ids = list(self.cfg.get("phase2_attacks", ids))
            if self.last_attack == "finisher_combo":
                ids = [i for i in ids if i != "finisher_combo"] or ids
        choices = [i for i in ids if i != self.last_attack] or ids
        return self.rng.choice(choices)

    def _start_attack(self, player) -> None:
        self.attack_id = self._choose_attack()
        self.last_attack = self.attack_id
        self.attack = ATTACKS[self.attack_id]
        self.attack_frame = 0
        self.hit_flags.clear()
        self.telegraph_fired = False
        self.change_state("windup")
        self.anim.play("attack", restart=True)
        self._face(player)
        self.vx = 0.0

    def _update_attack(self, room, player, projectiles: list[Projectile]) -> None:
        if self.attack is None:
            self.change_state("approach")
            return
        atk = self.attack
        phases = atk["phases"]
        windup = int(phases["windup"])
        active = int(phases["active"])
        recovery = int(phases["recovery"])
        total = windup + active + recovery
        self.attack_frame += 1
        f = self.attack_frame

        if self.state == "windup":
            self._face(player)
            self.anim.play("attack")
            flash_at = int(atk.get("telegraph", {}).get("flash", windup // 2))
            if not self.telegraph_fired and f >= flash_at:
                self.telegraph_fired = True
                self.flash_timer = 9
                self.audio.play(atk.get("telegraph", {}).get("sound", "whoosh_mid"), 0.7 if not self.boss else 0.9)
                shake = float(atk.get("telegraph", {}).get("shake", 0))
                if shake:
                    self.fx.add_shake(shake)
                if self.ranged:
                    self.fx.ring(self.centerx + self.facing * 30, self.rect.top + 44, (232, 172, 90), 6, 3, 12)
            if f >= windup:
                self.change_state("active")
                self.hit_flags.clear()
                if atk.get("ranged"):
                    self._spawn_projectile(player, projectiles)
            self.vx = approach(self.vx, 0, 1400 / 60.0)
            self._physics(room)
            return

        if self.state == "active":
            active_f = f - windup
            self.anim.play("attack")
            if not atk.get("ranged") and active_f <= 3:
                self.vx = self.facing * float(atk.get("lunge", 0.0))
            else:
                self.vx = approach(self.vx, 0, 1300 / 60.0)
            self._physics(room)
            hit_frames = atk.get("hit_frames", [0])
            if active_f in hit_frames and active_f not in self.hit_flags:
                self.hit_flags.add(active_f)
                if not atk.get("ranged"):
                    hr = self.attack_hitbox()
                    if hr.colliderect(player.rect):
                        result = player.take_attack(self, atk, f, int(atk.get("damage", 1)))
                        if result in ("hit", "guardbreak"):
                            self.fx.sand(player.centerx, player.rect.centery, 8, (210, 150, 80))
            if active_f >= active:
                self.change_state("recovery")
            return

        if self.state == "recovery":
            self.vx = approach(self.vx, 0, 1500 / 60.0)
            self._physics(room)
            self.anim.play("attack")
            if f >= total:
                self.attack = None
                self.attack_id = None
                self.cd = int(self.cooldown_max * (0.68 if self.boss and self.phase == 2 else 1.0))
                self.change_state("approach")

    def attack_hitbox(self) -> pygame.Rect:
        atk = self.attack or {}
        hb = atk.get("hitbox", {})
        off_x = int(hb.get("offset_x", 20))
        off_y = int(hb.get("offset_y", 10))
        w = int(hb.get("width", 60))
        h = int(hb.get("height", 60))
        if self.facing >= 0:
            x = self.centerx + off_x
        else:
            x = self.centerx - off_x - w
        return pygame.Rect(int(x), int(self.rect.top + off_y), w, h)

    def _spawn_projectile(self, player, projectiles: list[Projectile]) -> None:
        atk = self.attack or {}
        proj = atk.get("projectile", {})
        kind = proj.get("type", "arrow")
        speed = float(proj.get("speed", 420))
        x = self.centerx + self.facing * 28
        y = self.rect.top + 44
        dx = player.centerx - x
        dy = (player.rect.top + 44) - y
        length = max(1.0, math.hypot(dx, dy))
        vx = dx / length * speed
        vy = dy / length * speed
        if kind == "sand":
            y = self.rect.top + 54
            vx = self.facing * speed
            vy = 0.0
        projectiles.append(Projectile(kind, x, y, vx, vy, atk))
        self.audio.play("arrow" if kind == "arrow" else "sand_wave", 0.7)

    # ------------------------------------------------------------------
    def on_parried(self, perfect: bool) -> None:
        if self.dead:
            return
        if self.state not in ("windup", "active"):
            return
        stun = int(PLAYER["parry"]["stun_perfect"] if perfect else PLAYER["parry"]["stun_normal"])
        if self.boss:
            stun = int(stun * 0.72)
        self.stun_timer = stun
        self.change_state("stunned")
        self.attack = None
        self.attack_id = None
        self.flash_timer = 10
        self.vx = -self.facing * (180 if perfect else 110)
        self.fx.flash((255, 244, 210), 80, 26)
        self.fx.sand(self.centerx, self.rect.top + 44, 22 if perfect else 14, (248, 214, 138))
        self.fx.text(self.centerx, self.rect.top - 36, "STUNNED" if not perfect else "OPEN", (255, 228, 150), 20)

    def hurt(self, damage: int, knockback: float, source_x: float) -> None:
        if self.dead:
            return
        self.hp -= damage
        self.flash_timer = 6
        self.fx.sand(self.centerx, self.rect.top + 48, 12, (220, 160, 88))
        self.fx.sparks(self.centerx + sign(self.centerx - source_x) * 14, self.rect.top + 48, 8, (248, 218, 158), 220)
        self.audio.play("hit", 0.8)
        if self.hp <= 0:
            self.die(source_x)
            return
        self.change_state("hurt")
        self.stun_timer = 16 if not self.boss else 10
        direction = 1 if self.centerx >= source_x else -1
        self.vx = direction * knockback * (0.18 if self.boss else 1.0)
        self.attack = None
        self.attack_id = None
        self.cd = max(self.cd, 20)
        if self.boss and self.phase == 1 and self.hp <= int(self.cfg.get("phase2_hp", 0)):
            self._enter_phase_two()

    def _enter_phase_two(self) -> None:
        self.phase = 2
        self.cooldown_max = int(self.cfg.get("phase2_cooldown", self.cooldown_max))
        self.cd = 0
        self.audio.play("boss_roar", 0.9)
        self.fx.flash((176, 78, 58), 130, 18)
        self.fx.add_shake(10)
        self.fx.sand(self.centerx, self.rect.centery, 38, (224, 146, 200))
        self.fx.text(self.centerx, self.rect.top - 60, "THE VIZIER UNBOUND", (250, 182, 120), 26)

    def die(self, source_x: float) -> None:
        self.hp = 0
        self.dead = True
        self.state = "dead"
        self.death_timer = 120
        self.vx = (1 if self.centerx >= source_x else -1) * 130
        self.vy = -180
        self.audio.play("death" if not self.boss else "boss_roar", 0.8)
        self.fx.sand(self.centerx, self.rect.centery, 26 if not self.boss else 48, (226, 170, 92))
        self.fx.add_shake(5 if not self.boss else 12)
        self.anim.play("die", restart=True)

    # ------------------------------------------------------------------
    def _physics(self, room) -> None:
        self.vy = min(1150.0, self.vy + 1850.0 / 60.0)
        self._move_x(self.vx / 60.0, room)
        self._move_y(self.vy / 60.0, room)

    def _move_x(self, dx: float, room) -> None:
        if dx == 0:
            return
        self.x += dx
        rect = self.rect
        for solid in room.solids:
            if rect.colliderect(solid):
                if dx > 0:
                    self.x = solid.left - self.w
                else:
                    self.x = solid.right
                rect = self.rect
                self.vx = 0
        self.x = clamp(self.x, 8.0, 1280.0 - self.w - 8.0)

    def _move_y(self, dy: float, room) -> None:
        self.grounded = False
        if dy == 0:
            return
        self.y += dy
        rect = self.rect
        for solid in room.solids:
            if rect.colliderect(solid):
                if dy > 0:
                    self.y = solid.top - self.h
                    self.grounded = True
                else:
                    self.y = solid.bottom
                rect = self.rect
                self.vy = 0
                if dy > 0:
                    break

    # ------------------------------------------------------------------
    def draw(self, surface: pygame.Surface, room, debug: bool = False) -> None:
        rect = self.rect
        cx = rect.centerx
        # shadow
        sh = pygame.Surface((56, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 95), sh.get_rect())
        surface.blit(sh, (cx - 28, rect.bottom - 8))

        if self.boss:
            pulse = 0.5 + 0.5 * math.sin(self.anim.clock * 0.09 + self.aura_phase)
            aura = pygame.Surface((140, 180), pygame.SRCALPHA)
            color = (168, 92, 220) if self.phase == 2 else (220, 168, 92)
            for i, scale in enumerate((1.0, 0.78, 0.56, 0.34)):
                w = int(140 * scale)
                h = int(180 * scale)
                a = int((3 + pulse * 3) * (i + 1))
                pygame.draw.ellipse(
                    aura,
                    with_alpha(color, a),
                    pygame.Rect((140 - w) // 2, (180 - h) // 2, w, h),
                )
            surface.blit(aura, (cx - 70, rect.bottom - 175), special_flags=pygame.BLEND_RGBA_ADD)

        white = self.flash_timer > 0
        alpha = 255
        if self.dead:
            alpha = int(clamp(self.death_timer * 2.4, 40, 255))
        if self.state == "stunned":
            # small wobble
            wobble = math.sin(self.state_timer * 0.2) * 2
            AssetStore.draw_character(surface, self.anim.clip, self.anim.clock, cx + wobble, self.feet_y, self.facing, white=white, alpha=alpha)
        else:
            AssetStore.draw_character(surface, self.anim.clip, self.anim.clock, cx, self.feet_y, self.facing, white=white, alpha=alpha)

        # crown for the Vizier
        if self.boss and not self.dead:
            top = self.feet_y - self.clips["idle"].right[0].get_height()
            cy = int(top + 8)
            pygame.draw.polygon(surface, (238, 190, 92), [(cx - 14, cy + 8), (cx - 14, cy - 4), (cx - 6, cy + 2), (cx, cy - 8), (cx + 6, cy + 2), (cx + 14, cy - 4), (cx + 14, cy + 8)])
            pygame.draw.line(surface, (146, 92, 42), (cx - 14, cy + 8), (cx + 14, cy + 8), 2)

        # health pips
        if not self.boss and self.hp < self.max_hp and not self.dead:
            total_w = 30
            for i in range(self.max_hp):
                px = cx - total_w / 2 + i * (total_w / self.max_hp)
                pygame.draw.rect(surface, (27, 20, 22), (int(px), int(rect.top) - 16, 8, 4))
                if i < self.hp:
                    pygame.draw.rect(surface, (198, 72, 58), (int(px), int(rect.top) - 16, 8, 4))

        # alert / stun markers
        if self.state == "alert" and not self.dead:
            bounce = math.sin(self.state_timer * 0.35) * 3
            pygame.draw.polygon(
                surface,
                (248, 208, 118),
                [(cx, rect.top - 40 + bounce), (cx - 7, rect.top - 28 + bounce), (cx + 7, rect.top - 28 + bounce)],
            )
            pygame.draw.rect(surface, (56, 34, 20), (cx - 1, rect.top - 26 + bounce, 2, 7))
            pygame.draw.circle(surface, (56, 34, 20), (cx, rect.top - 16 + bounce), 1)
        if self.state == "stunned" and not self.dead:
            for i in range(3):
                a = self.state_timer * 0.12 + i * math.tau / 3
                sx = cx + math.cos(a) * 20
                sy = rect.top - 24 + math.sin(a) * 5
                pygame.draw.circle(surface, (255, 232, 150), (int(sx), int(sy)), 3)
                pygame.draw.circle(surface, (255, 252, 232), (int(sx), int(sy)), 1)

        if self.state in ("windup", "active") and self.attack is not None and not self.dead:
            self._draw_telegraph(surface, room)

        if self.ranged and self.state == "windup" and self.attack is not None and not self.dead:
            self._draw_aim(surface)

        if debug:
            pygame.draw.rect(surface, (70, 220, 120), rect, 1)
            hr = self.attack_hitbox()
            if self.state == "active":
                pygame.draw.rect(surface, (250, 80, 60), hr, 1)
            from .utils import get_font
            font = get_font(14, serif=False)
            label = f"{self.state} hp{self.hp} f{self.state_timer}"
            surface.blit(font.render(label, True, (160, 255, 180)), (rect.centerx - 40, rect.top - 38))

    def _draw_telegraph(self, surface: pygame.Surface, room) -> None:
        atk = self.attack or {}
        parry = atk.get("parry", {})
        f = self.attack_frame
        cx = self.rect.centerx
        cy = self.rect.top + 44
        radius = 64 if not self.boss else 76
        # telegraph arc grows through the wind-up
        progress = clamp(f / max(1, int(atk["phases"]["windup"])), 0.0, 1.0)
        start = -1.1 if self.facing > 0 else math.pi + 1.1
        end = start + self.facing * (0.25 + progress * 1.5)
        arc = pygame.Surface((radius * 2 + 12, radius * 2 + 12), pygame.SRCALPHA)
        if self.facing < 0:
            start, end = end, start
        color = (232, 94, 62) if progress < 0.8 else (255, 208, 142)
        try:
            pygame.draw.arc(arc, (*color, 150), (6, 6, radius * 2, radius * 2), min(start, end), max(start, end), 4)
        except ValueError:
            pass
        surface.blit(arc, (int(cx) - radius - 6, int(cy) - radius - 6))

        if parry.get("can") and int(parry.get("start", -1)) <= f <= int(parry.get("end", -2)):
            # Glint during the actual parry window.
            a = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(self.anim.clock * 0.6))
            tipx = cx + self.facing * (radius * 0.95)
            tipy = cy - radius * 0.35
            pygame.draw.circle(surface, (255, 248, 220), (int(tipx), int(tipy)), 3)
            glint = pygame.Surface((24, 24), pygame.SRCALPHA)
            pygame.draw.circle(glint, (255, 244, 200, int(70 * a)), (12, 12), 12)
            surface.blit(glint, (int(tipx) - 12, int(tipy) - 12), special_flags=pygame.BLEND_RGBA_ADD)
            if f >= int(parry.get("perfect", 9999)):
                pygame.draw.circle(surface, (255, 255, 236), (int(tipx), int(tipy)), 5, 1)

    def _draw_aim(self, surface: pygame.Surface) -> None:
        atk = self.attack or {}
        flash = int(atk.get("telegraph", {}).get("flash", 20))
        if self.attack_frame < flash:
            return
        px, py = self.last_player
        sx = self.centerx + self.facing * 26
        sy = self.rect.top + 44
        t = clamp((self.attack_frame - flash) / max(1, int(atk["phases"]["windup"]) - flash), 0.0, 1.0)
        line = pygame.Surface((1280, 720), pygame.SRCALPHA)
        pygame.draw.line(line, (242, 88, 62, int(40 + 100 * t)), (int(sx), int(sy)), (int(px), int(py)), 1)
        pygame.draw.circle(line, (250, 126, 92, int(70 + 80 * t)), (int(px), int(py)), 7, 1)
        surface.blit(line, (0, 0))
