"""Game orchestration: fixed timestep, rooms, combat resolution and screens."""
from __future__ import annotations

import json
import math
import os

import pygame

from .assets import AssetStore
from .audio import Audio
from .enemy import Enemy
from .fx import FX
from .input import Input
from .level import Pickup, Room
from .player import Player
from .projectile import Projectile
from .settings import BASE_DIR, FIXED_DT, FPS, ROOMS, SCREEN_HEIGHT, SCREEN_WIDTH, TIMER
from . import ui
from .utils import clamp


class Game:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.world = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assets = AssetStore()
        self.audio = Audio()
        self.fx = FX()
        self.input = Input()
        self.clock = pygame.time.Clock()
        self.rooms = [Room(data, i) for i, data in enumerate(ROOMS)]
        self.room_index = 0
        self.player = Player(self.assets, self.rooms[0].spawn, self.audio, self.fx)
        self.projectiles: list[Projectile] = []
        self.state = "title"
        self.running = True
        self.frame = 0
        self.title_time = 0
        self.time_left = float(TIMER["start_seconds"])
        self.elapsed = 0.0
        self.deaths = 0
        self.kills = 0
        self.shards = 0
        self.parries = 0
        self.perfects = 0
        self.debug = False
        self.god_mode = False
        self.banner_timer = 0
        self.banner_name = ""
        self.banner_sub = ""
        self.transition: dict | None = None
        self.death_seq = 0
        self.victory_seq = 0
        self.toast = ""
        self.toast_timer = 0
        self.best = self._load_save()
        self._prepare_run()
        self.state = "title"

    # ------------------------------------------------------------------
    def _load_save(self) -> dict:
        path = self._save_path()
        if path is None:
            return {}
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def _write_save(self) -> None:
        path = self._save_path()
        if path is None:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.best, fh, indent=2)
        except OSError:
            pass

    @staticmethod
    def _save_path():
        if os.environ.get("SANDGLASS_NO_SAVE"):
            return None
        return BASE_DIR / "save.json"

    def _prepare_run(self) -> None:
        self.time_left = float(TIMER["start_seconds"])
        self.elapsed = 0.0
        self.deaths = 0
        self.kills = 0
        self.shards = 0
        self.parries = 0
        self.perfects = 0
        self.projectiles.clear()
        self.fx.reset()
        self.banner_timer = 0
        self.transition = None
        self.death_seq = 0
        self.victory_seq = 0
        self.toast = ""
        self.toast_timer = 0
        for room in self.rooms:
            room.reset()
            room.enemies = []
        self._enter_room(0)
        self.player.hearts = self.player.max_hearts
        self.player.stamina = self.player.max_stamina
        self.player.stats_parries = 0
        self.player.stats_perfect = 0

    def start_run(self) -> None:
        self._prepare_run()
        self.state = "playing"
        self.frame = 0
        self.fx.flash((255, 236, 190), 80, 18)
        self._show_toast("THE HOURGLASS TURNS", 110)

    def _enter_room(self, index: int) -> None:
        self.room_index = int(clamp(index, 0, len(self.rooms) - 1))
        room = self.room
        room.reset()
        room.enemies = []
        for i, edata in enumerate(room.data.get("enemies", [])):
            enemy = Enemy(
                edata["type"],
                float(edata["x"]),
                float(edata.get("y", room.floor_y)),
                edata.get("patrol"),
                self.assets,
                self.audio,
                self.fx,
                seed=index * 31 + i,
            )
            room.enemies.append(enemy)
        room.cleared = not room.enemies
        self.projectiles.clear()
        self.player.spawn_at(room.spawn)
        self.player.hearts = max(1, self.player.hearts)
        self.fx.reset()
        self.banner_timer = 190
        self.banner_name = room.name
        self.banner_sub = room.subtitle
        self.audio.set_boss_mode(room.is_boss)
        if room.is_boss:
            self.audio.play("boss_roar", 0.6)

    @property
    def room(self) -> Room:
        return self.rooms[self.room_index]

    def _show_toast(self, text: str, frames: int = 100) -> None:
        self.toast = text
        self.toast_timer = frames

    def _notify_mute(self) -> None:
        muted = self.audio.toggle_mute()
        self._show_toast("SOUND MUTED" if muted else "SOUND ON", 80)

    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.WINDOWFOCUSLOST and self.state == "playing":
            self.state = "paused"
            return

        if event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_ESCAPE:
                if self.state == "playing":
                    self.state = "paused"
                elif self.state == "paused":
                    self.state = "playing"
                elif self.state in ("game_over", "victory"):
                    self.state = "title"
                elif self.state == "title":
                    self.running = False
                return
            if key == pygame.K_m:
                self._notify_mute()
                return
            if key == pygame.K_F1:
                self.debug = not self.debug
                self._show_toast("DEBUG ON" if self.debug else "DEBUG OFF", 70)
                return
            if key == pygame.K_F2:
                self.god_mode = not self.god_mode
                self._show_toast("GOD MODE" if self.god_mode else "MORTAL AGAIN", 80)
                return
            if key == pygame.K_F3 and self.state == "playing":
                self._debug_skip_room()
                return
            if key == pygame.K_F4 and self.state == "playing":
                self.player.heal(1)
                self.player.stamina = self.player.max_stamina
                self._show_toast("RESTORED", 60)
                return

            if self.state == "title":
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.start_run()
                return
            if self.state == "paused":
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.state = "playing"
                elif key == pygame.K_q:
                    self.state = "title"
                return
            if self.state in ("game_over", "victory"):
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_r):
                    self.start_run()
                return

        self.input.handle_event(event)

    def _debug_skip_room(self) -> None:
        if self.room_index < len(self.rooms) - 1:
            self._enter_room(self.room_index + 1)
            self.fx.flash((240, 220, 160), 80, 20)
        else:
            self.state = "victory"
            self._record_victory()

    # ------------------------------------------------------------------
    def update(self) -> None:
        self.frame += 1
        if self.state == "title":
            self.title_time += 1
            self.fx.update()
            return
        if self.state in ("paused",):
            return
        if self.state in ("game_over", "victory"):
            self.fx.update()
            return

        if self.death_seq > 0:
            self.death_seq -= 1
            self.fx.update()
            if self.death_seq <= 0:
                self._respawn_after_death()
            return

        if self.transition is not None:
            self.transition["timer"] += 1
            t = self.transition["timer"]
            if t == 26 and not self.transition.get("switched"):
                self.transition["switched"] = True
                if self.room_index + 1 >= len(self.rooms):
                    self._trigger_victory("door")
                else:
                    self._enter_room(self.room_index + 1)
                    self.player.heal(1)
                    self.player.invuln = 40
                    self._show_toast(self.room.name, 80)
            self.fx.update()
            if t >= 52:
                self.transition = None
            return

        if self.victory_seq > 0:
            self.victory_seq -= 1
            self.fx.update()
            if self.victory_seq <= 0:
                self.state = "victory"
                self._record_victory()
            return

        if self.fx.hitstop > 0:
            self.fx.update()
            return

        inp = self.input
        self.elapsed += FIXED_DT
        self.time_left -= FIXED_DT
        if self.time_left <= 0:
            self.time_left = 0
            self._trigger_game_over()
            return

        if self.god_mode:
            self.player.invuln = max(self.player.invuln, 2)

        self.room.update(self.frame, self.audio)
        self.player.update(inp, self.room)
        for enemy in list(self.room.enemies):
            enemy.update(self.room, self.player, self.projectiles)
        self.room.enemies = [e for e in self.room.enemies if not e.removed]

        for proj in self.projectiles:
            proj.update(self.room)
        self._resolve_player_attack()
        self._resolve_projectiles()
        self.projectiles = [p for p in self.projectiles if not p.dead]
        self._resolve_spikes()
        self._collect_pickups()

        if self.player.death_finished and self.death_seq <= 0:
            self.death_seq = 80
            self.audio.play("death", 0.6)

        # clear announcement
        if self.room.cleared and self.room.clear_banner_timer == 180:
            self._show_toast("THE WAY IS OPEN", 130)

        # boss victory
        if self.room.is_boss and self.room.enemies and all(e.dead for e in self.room.enemies):
            if self.victory_seq <= 0 and self.state == "playing":
                self._trigger_victory("boss")

        if self.room.door_triggered(self.player) and self.transition is None:
            if self.room_index + 1 >= len(self.rooms):
                self._trigger_victory("door")
            else:
                self.transition = {"timer": 0, "switched": False}
                self.audio.play("door", 0.7)
                self.fx.flash((255, 238, 196), 70, 18)

        if self.banner_timer > 0:
            self.banner_timer -= 1
        if self.toast_timer > 0:
            self.toast_timer -= 1
        self.fx.update()

    # ------------------------------------------------------------------
    def _resolve_player_attack(self) -> None:
        ar = self.player.attack_rect()
        if ar is None:
            return
        damage = int(self.player.attack["damage"])
        knock = float(self.player.attack.get("knockback", 220))
        for enemy in self.room.enemies:
            if enemy.dead or self.player.has_hit(enemy):
                continue
            if ar.colliderect(enemy.rect):
                self.player.register_hit(enemy)
                enemy.hurt(damage, knock, self.player.centerx)
                self.fx.hitstop = max(self.fx.hitstop, 3)
                self.fx.add_shake(4)
                self.fx.sparks(ar.centerx, ar.centery, 12, (255, 230, 170), 260)
                if enemy.dead:
                    self.kills += 1
                    self.fx.text(enemy.centerx, enemy.rect.top - 20, "FELLED", (240, 202, 132), 20)
        for jar in self.room.jars:
            if jar.broken:
                continue
            if ar.colliderect(jar.rect):
                self.room.break_jar(jar)
                self.audio.play("jar", 0.7)
                self.fx.dust(jar.cx, jar.base_y - 20, 12, (196, 140, 88))
                self.fx.text(jar.cx, jar.base_y - 62, "BROKEN", (222, 190, 140), 16)
        for proj in self.projectiles:
            if proj.dead:
                continue
            if ar.colliderect(proj.rect):
                proj.dead = True
                self.audio.play("block", 0.6)
                self.fx.sparks(proj.x, proj.y, 10, (255, 236, 180), 240)
                self.fx.text(proj.x, proj.y - 18, "CUT DOWN", (242, 224, 176), 16)

    def _resolve_projectiles(self) -> None:
        for proj in self.projectiles:
            if proj.dead:
                continue
            if proj.rect.colliderect(self.player.rect):
                result = self.player.take_attack(proj, proj.attack_def, 0, proj.damage)
                proj.dead = True
                if result in ("hit", "guardbreak"):
                    self.fx.sand(self.player.centerx, self.player.rect.centery, 8, (206, 152, 92))

    def _resolve_spikes(self) -> None:
        for spike in self.room.spikes:
            if spike.damaging and spike.damage_rect().colliderect(self.player.rect):
                self.player.take_damage(1, spike.x + spike.w / 2)
                self.fx.add_shake(4)

    def _collect_pickups(self) -> None:
        for p in self.room.collect_pickups(self.player):
            if p.kind == "health":
                if self.player.heal(1):
                    self.audio.play("pickup", 0.7)
                    self.fx.text(self.player.centerx, self.player.rect.top - 12, "+ SAND", (246, 156, 128), 22)
                else:
                    self.player.add_stamina(40)
                    self.audio.play("pickup", 0.5)
                    self.fx.text(self.player.centerx, self.player.rect.top - 12, "+ GUARD", (246, 206, 132), 20)
            else:
                self.time_left += float(TIMER["shard_seconds"])
                self.shards += 1
                self.audio.play("shard", 0.8)
                self.fx.flash((120, 240, 220), 55, 24)
                self.fx.text(self.player.centerx, self.player.rect.top - 14, f"+{int(TIMER['shard_seconds'])} SECONDS", (150, 244, 230), 22)

    # ------------------------------------------------------------------
    def _respawn_after_death(self) -> None:
        self.deaths += 1
        self.player.stats_parries = self.parries
        self.player.stats_perfect = self.perfects
        self.time_left -= float(TIMER["death_penalty_seconds"])
        if self.time_left <= 0:
            self.time_left = 0
            self._trigger_game_over()
            return
        room = self.room
        room.reset()
        room.enemies = []
        for i, edata in enumerate(room.data.get("enemies", [])):
            room.enemies.append(
                Enemy(
                    edata["type"],
                    float(edata["x"]),
                    float(edata.get("y", room.floor_y)),
                    edata.get("patrol"),
                    self.assets,
                    self.audio,
                    self.fx,
                    seed=self.room_index * 31 + i,
                )
            )
        room.cleared = not room.enemies
        self.player.respawn()
        self.player.invuln = 70
        self.projectiles.clear()
        self.banner_timer = 140
        self.banner_name = "THE SAND REMEMBERS"
        self.banner_sub = f"The hour is lighter by {int(TIMER['death_penalty_seconds'])} seconds."
        self.fx.flash((190, 44, 42), 100, 22)

    def _trigger_game_over(self) -> None:
        self.state = "game_over"
        self.audio.play("death", 0.8)

    def _trigger_victory(self, reason: str) -> None:
        if self.victory_seq > 0 or self.state == "victory":
            return
        self.victory_seq = 170
        self.audio.play("victory", 0.9)
        self.fx.flash((255, 246, 214), 150, 10)
        self.fx.add_shake(4)
        self._show_toast("THE HOURGLASS IS YOURS", 170)

    def _record_victory(self) -> None:
        self.parries = self.player.stats_parries
        self.perfects = self.player.stats_perfect
        best = self.best.get("best_time")
        if best is None or self.elapsed < best:
            self.best = {"best_time": round(self.elapsed, 2), "best_deaths": self.deaths}
            self._write_save()

    # ------------------------------------------------------------------
    def _draw_world(self) -> None:
        world = self.world
        room = self.room
        room.draw_background(world)
        room.door.draw(world, self.frame)
        for spike in room.spikes:
            spike.draw(world, self.frame)
        for p in room.pickups:
            p.draw_ground_glow(world)
        for jar in room.jars:
            jar.draw(world, self.frame)
        for p in room.pickups:
            p.draw(world)

        actors = []
        for e in room.enemies:
            actors.append((e.feet_y, "enemy", e))
        actors.append((self.player.feet_y, "player", self.player))
        actors.sort(key=lambda t: t[0])
        for _, kind, actor in actors:
            if kind == "enemy":
                actor.draw(world, room, debug=self.debug)
            else:
                actor.draw(world, room)
                if self.debug:
                    pygame.draw.rect(world, (90, 220, 250), actor.rect, 1)
                    ar = actor.attack_rect()
                    if ar:
                        pygame.draw.rect(world, (250, 90, 70), ar, 1)

        for p in self.projectiles:
            p.draw(world)
        self.fx.draw(world)

        if self.debug:
            self._draw_debug(world)

    def _draw_debug(self, surface: pygame.Surface) -> None:
        room = self.room
        for spike in room.spikes:
            pygame.draw.rect(surface, (240, 80, 60), spike.damage_rect(), 1)
        for solid in room.solids:
            pygame.draw.rect(surface, (80, 180, 120), solid, 1)
        p = self.player
        lines = [
            f"FPS {self.clock.get_fps():5.1f}   STATE {self.state}",
            f"PLAYER {p.action:7} grounded={p.grounded} vy={p.vy:7.1f} stamina={p.stamina:5.1f}",
            f"ROOM {room.id:10} enemies={len(room.enemies)} cleared={room.cleared} timer={self.time_left:6.1f}",
            f"KILLS {self.kills}  DEATHS {self.deaths}  PARRY {self.parries}  PERFECT {self.perfects}",
        ]
        y = SCREEN_HEIGHT - 96
        for line in lines:
            ui.draw_text(surface, line, 15, (150, 255, 190), (18, y), serif=False, shadow=(0, 0, 0, 200))
            y += 20
        for i, e in enumerate(room.enemies):
            ui.draw_text(
                surface,
                f"{i}:{e.kind} {e.state} hp{e.hp} cd{e.cd}",
                13,
                (255, 220, 150),
                (18, 120 + i * 16),
                serif=False,
                shadow=(0, 0, 0, 200),
            )

    def render(self) -> None:
        screen = self.screen
        if self.state == "title":
            ui.draw_title(screen, self)
            return

        self._draw_world()
        offset = self.fx.shake_offset() if self.state == "playing" else (0, 0)
        screen.fill((7, 5, 9))
        screen.blit(self.world, offset)

        if self.fx.flash_alpha > 0:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((*self.fx.flash_color, int(clamp(self.fx.flash_alpha, 0, 255))))
            screen.blit(overlay, (0, 0))
        if self.fx.tint_alpha > 0:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((*self.fx.tint_color, int(clamp(self.fx.tint_alpha, 0, 255))))
            screen.blit(overlay, (0, 0))

        ui.draw_hud(screen, self)
        ui.draw_banner(screen, self)
        ui.draw_hint(screen, self)
        ui.draw_toast(screen, self)

        if self.debug:
            ui.draw_debug_header(screen, self)

        if self.transition is not None:
            ui.draw_fade(screen, self._transition_alpha())
        if self.death_seq > 0:
            t = 1.0 - self.death_seq / 80
            ui.draw_fade(screen, int(clamp(t * 300, 0, 300)))
        if self.victory_seq > 0:
            t = 1.0 - self.victory_seq / 170
            ui.draw_fade(screen, int(clamp((t - 0.55) * 420, 0, 190)))

        if self.state == "paused":
            ui.draw_pause(screen, self)
        elif self.state == "game_over":
            ui.draw_game_over(screen, self)
        elif self.state == "victory":
            ui.draw_victory(screen, self)

    def _transition_alpha(self) -> int:
        if not self.transition:
            return 0
        t = self.transition["timer"]
        if t < 26:
            return int(clamp(t / 26 * 270, 0, 270))
        return int(clamp((52 - t) / 26 * 270, 0, 270))

    # ------------------------------------------------------------------
    def run(self) -> None:
        accumulator = 0.0
        while self.running:
            self.input.begin_frame()
            for event in pygame.event.get():
                self.handle_event(event)
                if not self.running:
                    break
            if not self.running:
                break

            dt = min(self.clock.tick(FPS) / 1000.0, 0.09)
            accumulator += dt
            steps = 0
            while accumulator >= FIXED_DT and steps < 5:
                self.update()
                accumulator -= FIXED_DT
                steps += 1

            self.render()
            pygame.display.flip()
            self.input.pressed.clear()
            self.input.released.clear()

    def step(self) -> None:
        """One fixed update, used by tests and screenshot tools."""
        self.update()
