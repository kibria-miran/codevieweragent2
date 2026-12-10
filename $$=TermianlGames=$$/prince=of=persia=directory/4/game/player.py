"""The Sandglass Prince: movement, platforming, guard/parry combat."""
from __future__ import annotations

import math

import pygame

from .assets import Animator, AssetStore
from .input import GUARD, JUMP, LEFT, RIGHT, ROLL, SLASH, THRUST
from .settings import PLAYER
from .utils import clamp, sign


class Player:
    def __init__(self, assets: AssetStore, spawn: tuple[float, float], audio, fx) -> None:
        self.clips = assets.character(148.0, None)
        self.anim = Animator(self.clips)
        self.audio = audio
        self.fx = fx
        self.w = 40
        self.h = 96
        self.x = float(spawn[0] - self.w / 2)
        self.y = float(spawn[1] - self.h)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.grounded = False
        self.was_grounded = False
        self.coyote = 0
        self.jump_buffer = 0
        self.max_hearts = int(PLAYER["max_hearts"])
        self.hearts = self.max_hearts
        self.max_stamina = float(PLAYER["max_stamina"])
        self.stamina = self.max_stamina
        self.stamina_delay = 0
        self.blocking = False
        self.parry_buffer = 0
        self.parry_cd = 0
        self.parry_flash = 0
        self.action = "normal"
        self.attack_name = ""
        self.attack = None
        self.attack_frame = 0
        self.attack_hit_ids: set[int] = set()
        self.roll_timer = 0
        self.roll_cd = 0
        self.hurt_timer = 0
        self.invuln = 0
        self.white_timer = 0
        self.death_timer = 0
        self.death_finished = False
        self.step_frame = 0
        self.sound_cooldown = 0
        self.spawn = (float(spawn[0]), float(spawn[1]))
        self.stats_parries = 0
        self.stats_perfect = 0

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

    def spawn_at(self, spawn: tuple[float, float]) -> None:
        self.spawn = (float(spawn[0]), float(spawn[1]))
        self.x = spawn[0] - self.w / 2
        self.y = spawn[1] - self.h
        self.vx = 0
        self.vy = 0
        self.facing = 1
        self.grounded = False
        self.action = "normal"
        self.attack = None
        self.attack_frame = 0
        self.attack_hit_ids.clear()
        self.roll_timer = 0
        self.hurt_timer = 0
        self.death_timer = 0
        self.death_finished = False
        self.invuln = 40
        self.blocking = False
        self.stamina = self.max_stamina
        self.anim.play("idle", restart=True)

    def respawn(self) -> None:
        self.hearts = self.max_hearts
        self.spawn_at(self.spawn)

    # ------------------------------------------------------------------
    def update(self, inp, room) -> None:
        self.anim.tick()
        self.was_grounded = self.grounded
        if self.invuln > 0:
            self.invuln -= 1
        if self.white_timer > 0:
            self.white_timer -= 1
        if self.parry_cd > 0:
            self.parry_cd -= 1
        if self.parry_buffer > 0:
            self.parry_buffer -= 1
        if self.parry_flash > 0:
            self.parry_flash -= 1
        if self.roll_cd > 0:
            self.roll_cd -= 1
        if self.sound_cooldown > 0:
            self.sound_cooldown -= 1
        self.stamina_delay = max(0, self.stamina_delay - 1)

        if self.action == "dying":
            self._update_dying(room)
            return
        if self.action == "hurt":
            self._update_hurt(room)
            return
        if self.action == "roll":
            self._update_roll(room)
            return
        if self.action == "attack":
            self._update_attack(room)
            return

        self._update_normal(inp, room)

    # ------------------------------------------------------------------
    def _update_normal(self, inp, room) -> None:
        # guard / parry input
        if inp.any_pressed(GUARD):
            self.parry_buffer = int(PLAYER["parry"]["buffer_frames"])
        self.blocking = (
            inp.any_held(GUARD)
            and self.grounded
            and self.stamina > 0
            and self.parry_cd <= 0
        )

        move = 0
        if inp.any_held(LEFT):
            move -= 1
        if inp.any_held(RIGHT):
            move += 1

        if inp.any_pressed(JUMP):
            self.jump_buffer = int(PLAYER["jump_buffer_frames"])

        # jump
        if self.jump_buffer > 0 and (self.grounded or self.coyote > 0) and not self.blocking:
            self.vy = float(PLAYER["jump_velocity"])
            self.grounded = False
            self.coyote = 0
            self.jump_buffer = 0
            if self.action == "normal" and self.hurt_timer == 0:
                self.audio.play("jump", 0.55)
                self.fx.dust(self.centerx, self.feet_y, 5)
        if self.jump_buffer > 0:
            self.jump_buffer -= 1
        if inp.any_released(JUMP) and self.vy < -240:
            self.vy *= 0.46

        # roll
        if inp.any_pressed(ROLL) and self.grounded and self.roll_cd <= 0 and not self.blocking:
            if move != 0:
                self.facing = move
            self.action = "roll"
            self.roll_timer = int(PLAYER["roll_frames"])
            self.grounded = False
            self.vy = min(self.vy, -60.0)
            self.audio.play("roll", 0.55)
            self.anim.play("roll", restart=True)
            self.fx.dust(self.centerx, self.feet_y, 7)
            self._physics(room)
            return

        # attacks
        if inp.any_pressed(SLASH) and not self.blocking:
            self._start_attack("slash")
            self._physics(room)
            return
        if inp.any_pressed(THRUST) and not self.blocking:
            self._start_attack("thrust")
            self._physics(room)
            return

        # face the movement direction
        if move != 0:
            self.facing = move

        target = move * float(PLAYER["move_speed"])
        if self.blocking:
            target *= 0.34
        accel = float(PLAYER["accel_ground"] if self.grounded else PLAYER["accel_air"])
        if move == 0:
            fric = float(PLAYER["friction_ground"] if self.grounded else PLAYER["accel_air"] * 0.45)
            if self.vx > 0:
                self.vx = max(0.0, self.vx - fric / 60.0)
            else:
                self.vx = min(0.0, self.vx + fric / 60.0)
        else:
            if self.vx < target:
                self.vx = min(target, self.vx + accel / 60.0)
            else:
                self.vx = max(target, self.vx - accel / 60.0)

        self._physics(room)

        # animation + footsteps
        if not self.grounded:
            anim = "jump"
        elif abs(self.vx) > 18:
            anim = "run"
        else:
            anim = "idle"
        self.anim.play(anim)
        if self.grounded and abs(self.vx) > 40 and not self.blocking:
            self.step_frame += 1
            if self.step_frame >= 13:
                self.step_frame = 0
                self.fx.dust(self.centerx - self.facing * 10, self.feet_y, 2)
        else:
            self.step_frame = 0

        if self.grounded:
            self.coyote = int(PLAYER["coyote_frames"])
        elif self.coyote > 0:
            self.coyote -= 1

        # landing feedback
        if self.grounded and not self.was_grounded and self.vy >= 0:
            self.fx.dust(self.centerx, self.feet_y, 8)
            if self.sound_cooldown <= 0:
                self.audio.play("land", 0.5)
                self.sound_cooldown = 8

        # stamina regeneration
        if self.stamina_delay <= 0 and not self.blocking:
            self.stamina = min(self.max_stamina, self.stamina + float(PLAYER["block"]["stamina_regen"]) / 60.0)

    # ------------------------------------------------------------------
    def _start_attack(self, name: str) -> None:
        data = dict(PLAYER["attacks"][name])
        data["name"] = name
        if name == "thrust":
            cost = data.get("stamina_cost", 0)
            if self.stamina < cost:
                return
            self.stamina -= cost
        self.action = "attack"
        self.attack_name = name
        self.attack = data
        self.attack_frame = 0
        self.attack_hit_ids.clear()
        self.vx = 0.0
        self.anim.play("attack", restart=True)
        self.audio.play("slash" if name == "slash" else "thrust", 0.6)

    def _update_attack(self, room) -> None:
        data = self.attack
        self.attack_frame += 1
        startup = data["startup"]
        active = data["active"]
        total = startup + active + data["recovery"]
        if self.attack_frame <= startup + active:
            lunge = float(data["lunge"]) * (1.0 - self.attack_frame / max(1, startup + active))
            self.vx = self.facing * lunge
        else:
            self.vx *= 0.80
        self._physics(room)
        if self.attack_frame >= total:
            self.action = "normal"
            self.attack = None
            self.attack_frame = 0

    def _update_roll(self, room) -> None:
        self.roll_timer -= 1
        t = self.roll_timer / max(1, int(PLAYER["roll_frames"]))
        speed = float(PLAYER["roll_speed"]) * (0.32 + 0.68 * t)
        self.vx = self.facing * speed
        self._physics(room)
        self.anim.play("roll")
        if self.roll_timer % 6 == 0:
            self.fx.dust(self.centerx, self.feet_y, 2)
        if self.roll_timer <= 0:
            self.action = "normal"
            self.roll_cd = int(PLAYER["roll_cooldown"])

    def _update_hurt(self, room) -> None:
        self.hurt_timer -= 1
        self.vx *= 0.90
        self._physics(room)
        self.anim.play("hurt")
        if self.hurt_timer <= 0:
            self.action = "normal"
            self.blocking = False

    def _update_dying(self, room) -> None:
        if self.death_timer > 0:
            self.death_timer -= 1
        self.vx *= 0.90
        self._physics(room)
        self.anim.play("die")
        if self.death_timer <= 0:
            self.death_finished = True

    # ------------------------------------------------------------------
    def _physics(self, room) -> None:
        self.vy = min(float(PLAYER["max_fall"]), self.vy + float(PLAYER["gravity"]) / 60.0)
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
    def attack_rect(self) -> pygame.Rect | None:
        if self.action != "attack" or self.attack is None:
            return None
        data = self.attack
        startup = data["startup"]
        active = data["active"]
        if not (startup <= self.attack_frame < startup + active):
            return None
        reach = data["reach"]
        cy = self.rect.top + data["box_offset_y"]
        cx = self.rect.centerx
        if self.facing >= 0:
            x = cx - 6
        else:
            x = cx + 6 - reach
        return pygame.Rect(int(x), int(cy), int(reach), int(data["box_height"]))

    def register_hit(self, target) -> None:
        self.attack_hit_ids.add(id(target))

    def has_hit(self, target) -> bool:
        return id(target) in self.attack_hit_ids

    # ------------------------------------------------------------------
    def take_attack(self, enemy, attack: dict, elapsed: int, damage: int) -> str:
        if self.action == "dying" or self.invuln > 0:
            return "dodged"
        if self.action == "roll" and self.roll_timer > int(PLAYER["roll_frames"]) - int(PLAYER["roll_iframes"]):
            return "dodged"
        ecx = enemy.rect.centerx
        facing_enemy = (ecx - self.centerx) * self.facing >= -12
        parry = attack.get("parry", {})
        parryable = bool(parry.get("can")) and parry.get("start", 0) <= elapsed <= parry.get("end", -1)
        if facing_enemy and parryable and self.parry_buffer > 0 and self.parry_cd <= 0:
            perfect = elapsed >= parry.get("perfect", 10_000)
            self.parry_buffer = 0
            self.parry_cd = int(PLAYER["parry"]["cooldown_frames"])
            self.parry_flash = 22
            self.stamina = min(self.max_stamina, self.stamina + float(PLAYER["parry"]["stamina_refund"]))
            self.fx.flash((255, 248, 225), 120, 26)
            self.fx.add_shake(9 if perfect else 6)
            self.fx.hitstop = 8 if perfect else 5
            self.fx.ring(self.centerx + self.facing * 20, self.rect.top + 38, (255, 245, 202), 10, 7, 18)
            self.fx.sparks(self.centerx + self.facing * 30, self.rect.top + 40, 22 if perfect else 14, (255, 246, 200), 380)
            self.fx.text(self.centerx, self.rect.top - 24, "PERFECT PARRY" if perfect else "PARRY",
                         (255, 234, 160) if perfect else (241, 225, 188), 26 if perfect else 22)
            self.audio.play("perfect" if perfect else "parry", 0.8)
            self.stats_parries += 1
            if perfect:
                self.stats_perfect += 1
            enemy.on_parried(perfect)
            return "perfect" if perfect else "parry"

        if facing_enemy and self.blocking and self.stamina > 0:
            cost = float(attack.get("block_stamina", PLAYER["block"]["stamina_per_hit"]))
            self.stamina_delay = int(PLAYER["block"]["regen_delay_frames"])
            if self.stamina >= cost:
                self.stamina -= cost
                self.fx.sparks(self.centerx + self.facing * 24, self.rect.top + 42, 8, (255, 212, 136), 180)
                self.fx.add_shake(2)
                self.audio.play("block", 0.7)
                self.vx = -self.facing * 60
                return "block"
            else:
                self.stamina = 0
                self.fx.text(self.centerx, self.rect.top - 20, "GUARD BROKEN", (238, 148, 112), 22)
                self.audio.play("guard_break", 0.8)
                self._damage(damage, ecx)
                return "guardbreak"

        self._damage(damage, ecx)
        return "hit"

    def take_damage(self, damage: int, source_x: float) -> None:
        self._damage(damage, source_x)

    def _damage(self, damage: int, source_x: float) -> None:
        if self.invuln > 0 or self.action == "dying":
            return
        if self.action == "roll" and self.roll_timer > int(PLAYER["roll_frames"]) - int(PLAYER["roll_iframes"]):
            return
        self.hearts -= damage
        self.white_timer = 12
        self.fx.flash((152, 26, 34), 120, 14)
        self.fx.add_shake(11)
        self.fx.hitstop = 5
        self.fx.sand(self.centerx, self.rect.centery, 16, (196, 62, 48))
        if self.hearts <= 0:
            self.hearts = 0
            self.start_dying(source_x)
            return
        self.action = "hurt"
        self.hurt_timer = int(PLAYER["hurt_frames"])
        self.invuln = int(PLAYER["invuln_frames"])
        direction = -1 if source_x >= self.centerx else 1
        self.vx = direction * float(PLAYER["hurt_knockback_x"])
        self.vy = float(PLAYER["hurt_knockback_y"])
        self.grounded = False
        self.blocking = False
        self.audio.play("hurt", 0.8)
        self.anim.play("hurt", restart=True)

    def start_dying(self, source_x: float) -> None:
        if self.action == "dying":
            return
        self.action = "dying"
        self.death_timer = int(PLAYER["death_frames"])
        self.death_finished = False
        self.blocking = False
        self.vx = -180 if source_x >= self.centerx else 180
        self.vy = -260
        self.audio.play("player_die", 0.9)
        self.fx.add_shake(7)
        self.fx.sand(self.centerx, self.rect.centery, 20, (196, 142, 74))
        self.anim.play("die", restart=True)

    def heal(self, amount: int = 1) -> bool:
        if self.hearts >= self.max_hearts:
            return False
        self.hearts = min(self.max_hearts, self.hearts + amount)
        return True

    def add_stamina(self, amount: float) -> None:
        self.stamina = min(self.max_stamina, self.stamina + amount)

    # ------------------------------------------------------------------
    def ground_below(self, room) -> float:
        cx = self.centerx
        best = None
        feet = self.feet_y
        for solid in room.solids:
            if solid.left - 4 <= cx <= solid.right + 4 and solid.top >= feet - 3:
                if best is None or solid.top < best:
                    best = solid.top
        return float(best if best is not None else feet)

    def draw(self, surface: pygame.Surface, room) -> None:
        rect = self.rect
        # shadow
        gy = self.ground_below(room)
        gap = max(0.0, gy - self.feet_y)
        alpha = int(clamp(120 - gap * 0.55, 25, 120))
        sh = pygame.Surface((int(48 + gap * 0.1), 14), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, alpha), sh.get_rect())
        surface.blit(sh, (rect.centerx - sh.get_width() // 2, int(gy) - 8))

        if self.invuln > 0 and self.action != "dying" and (self.invuln // 4) % 2 == 0:
            return

        clip = self.anim.clip
        clock = self.anim.clock
        white = self.white_timer > 0
        alpha = 255
        if self.action == "dying":
            alpha = int(clamp(self.death_timer * 3.2, 90, 255))
        AssetStore.draw_character(surface, clip, clock, self.centerx, self.feet_y, self.facing, white=white, alpha=alpha)

        # guard shimmer
        if self.blocking and self.action == "normal" and self.stamina > 0:
            cx = rect.centerx + self.facing * 22
            cy = rect.top + 42
            guard = pygame.Surface((90, 100), pygame.SRCALPHA)
            start = -1.15 if self.facing > 0 else 1.85
            end = 0.55 if self.facing > 0 else 3.55
            pygame.draw.arc(guard, (255, 218, 140, 150), (10, 10, 70, 80), start, end, 4)
            pygame.draw.arc(guard, (255, 244, 208, 70), (17, 17, 56, 66), start, end, 2)
            surface.blit(guard, (int(cx) - 45, int(cy) - 50))
            if self.parry_buffer > 0:
                pygame.draw.circle(surface, (255, 247, 210), (int(cx), int(cy)), 4)
                pygame.draw.circle(surface, (255, 236, 158), (int(cx), int(cy)), 8, 1)

        # attack trail
        if self.action == "attack" and self.attack is not None:
            startup = self.attack["startup"]
            active = self.attack["active"]
            frac = clamp((self.attack_frame - startup) / max(1, active), 0.0, 1.0)
            if 0.0 <= frac <= 1.0:
                self._draw_attack_trail(surface, frac)

        if self.parry_flash > 0:
            r = 18 + (22 - self.parry_flash) * 2
            ring = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(ring, (255, 244, 207, int(150 * self.parry_flash / 22)), (r + 4, r + 4), r, 2)
            surface.blit(ring, (rect.centerx - r - 4, rect.top + 40 - r - 4))

        if self.action == "dying" and self.death_finished:
            pass

    def _draw_attack_trail(self, surface: pygame.Surface, frac: float) -> None:
        rect = self.rect
        cx = rect.centerx
        cy = rect.top + 42
        if self.attack_name == "thrust":
            length = int(35 + 70 * math.sin(math.pi * frac))
            y = rect.top + 38
            if self.facing > 0:
                x0, x1 = cx + 8, cx + 8 + length
            else:
                x0, x1 = cx - 8, cx - 8 - length
            pygame.draw.line(surface, (255, 236, 174), (int(x0), int(y)), (int(x1), int(y)), 3)
            pygame.draw.line(surface, (255, 250, 224), (int(x0), int(y)), (int((x0 + x1) / 2), int(y)), 1)
            if frac > 0.2:
                pygame.draw.circle(surface, (255, 248, 210), (int(x1), int(y)), 3)
        else:
            radius = 48
            base_angle = -1.15 + frac * 1.9
            if self.facing < 0:
                base_angle = math.pi - base_angle
            pts = []
            for i in range(9):
                a = base_angle - 0.65 + i * 0.16
                r = radius * (0.72 + 0.28 * math.sin(math.pi * frac))
                pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
            if len(pts) >= 2:
                pygame.draw.lines(surface, (255, 233, 172), False, [(int(x), int(y)) for x, y in pts], 4)
                pygame.draw.lines(surface, (255, 251, 228), False, [(int(x), int(y)) for x, y in pts[2:-1]], 1)
