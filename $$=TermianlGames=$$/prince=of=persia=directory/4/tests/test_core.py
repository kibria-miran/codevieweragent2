"""Core gameplay tests for Sandglass Prince.

Run with:
    python3 -m unittest discover -s tests -v

The suite is fully headless: it forces SDL's dummy drivers before importing
pygame, and uses lightweight stand-ins for sprite, audio and FX services so the
tests exercise game logic rather than asset pipelines.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SANDGLASS_NO_SAVE", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game.assets import Clip  # noqa: E402
from game.enemy import Enemy  # noqa: E402
from game.player import Player  # noqa: E402
from game.settings import (  # noqa: E402
    ATTACKS,
    FIXED_DT,
    FPS,
    PLAYER,
    TIMER,
)


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeInput:
    def __init__(self) -> None:
        self.pressed: set[int] = set()
        self.held: set[int] = set()
        self.released: set[int] = set()

    def clear(self) -> None:
        self.pressed.clear()
        self.held.clear()
        self.released.clear()

    def any_pressed(self, keys) -> bool:
        return any(k in self.pressed for k in keys)

    def any_held(self, keys) -> bool:
        return any(k in self.held for k in keys)

    def any_released(self, keys) -> bool:
        return any(k in self.released for k in keys)


class FakeRoom:
    def __init__(self, floor: int = 600) -> None:
        self.floor_y = floor
        self.solids = [pygame.Rect(0, floor, 1280, 300)]


class FakeAudio:
    def play(self, *args, **kwargs) -> None:
        pass

    def set_boss_mode(self, flag: bool) -> None:
        pass

    def toggle_mute(self) -> bool:
        return False


class FakeFX:
    def __init__(self) -> None:
        self.hitstop = 0

    def reset(self) -> None:
        self.hitstop = 0

    def update(self) -> None:
        pass

    def add_shake(self, amount: float) -> None:
        pass

    def dust(self, *args, **kwargs) -> None:
        pass

    def flash(self, *args, **kwargs) -> None:
        pass

    def ring(self, *args, **kwargs) -> None:
        pass

    def sparks(self, *args, **kwargs) -> None:
        pass

    def sand(self, *args, **kwargs) -> None:
        pass

    def text(self, *args, **kwargs) -> None:
        pass


class FakeAssets:
    """Minimal AssetStore: one-frame clips for every animation."""

    def character(self, height: float, tint) -> dict[str, Clip]:
        surface = pygame.Surface((40, max(1, int(height))), pygame.SRCALPHA)
        clips: dict[str, Clip] = {}
        for name in ("idle", "run", "jump", "slide", "roll", "die", "attack", "hurt"):
            clips[name] = Clip(
                name=name,
                right=[surface],
                left=[surface],
                white_right=[surface],
                white_left=[surface],
                anchor=0.5,
                fps=8.0,
                loop=name not in ("die", "hurt"),
                height=int(height),
            )
        return clips


class DummyEnemy:
    def __init__(self, x: int, y: int = 480) -> None:
        self.rect = pygame.Rect(x, y, 40, 96)
        self.parried: bool | None = None

    def on_parried(self, perfect: bool) -> None:
        self.parried = perfect


class DummyTarget:
    """Player-shaped object for driving enemy AI without sprite work."""

    def __init__(self, x: int, y: int = 600) -> None:
        self.x = x
        self.y = y
        self.rect = pygame.Rect(x - 20, y - 96, 40, 96)
        self.action = "normal"
        self.damage_taken = 0

    @property
    def centerx(self) -> float:
        return float(self.rect.centerx)

    def take_attack(self, enemy, attack, elapsed, damage) -> str:
        self.damage_taken += damage
        return "hit"


def make_player(x: int = 640, floor: int = 600) -> Player:
    return Player(FakeAssets(), (x, floor), FakeAudio(), FakeFX())


def settle(player: Player, room: FakeRoom, frames: int = 8) -> None:
    inp = FakeInput()
    for _ in range(frames):
        player.update(inp, room)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
class ConfigTests(unittest.TestCase):
    def test_fixed_timestep_matches_fps(self) -> None:
        self.assertEqual(FPS, 60)
        self.assertAlmostEqual(FIXED_DT, 1.0 / 60.0)

    def test_core_tuning_values(self) -> None:
        self.assertEqual(PLAYER["max_hearts"], 4)
        self.assertEqual(TIMER["start_seconds"], 240)
        self.assertEqual(TIMER["death_penalty_seconds"], 20)
        for name in ("slash", "thrust"):
            for key in ("startup", "active", "recovery", "damage", "reach"):
                self.assertIn(key, PLAYER["attacks"][name])
        for name in ("overhead_slash", "horizontal_slash", "royal_slash"):
            self.assertTrue(ATTACKS[name]["parry"]["can"])


class PlayerMovementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.room = FakeRoom()
        self.player = make_player()

    def test_player_falls_and_lands_on_floor(self) -> None:
        self.assertFalse(self.player.grounded)
        settle(self.player, self.room)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.feet_y, self.room.floor_y, delta=1.0)

    def test_jump_leaves_the_ground_and_rises(self) -> None:
        settle(self.player, self.room)
        inp = FakeInput()
        inp.pressed.add(pygame.K_w)
        self.player.update(inp, self.room)
        self.assertFalse(self.player.grounded)
        self.assertLess(self.player.vy, 0.0)
        start_y = self.player.y
        inp.clear()
        for _ in range(8):
            self.player.update(inp, self.room)
        self.assertLess(self.player.y, start_y)

    def test_holding_right_accelerates_and_faces_right(self) -> None:
        settle(self.player, self.room)
        start_x = self.player.x
        inp = FakeInput()
        inp.held.add(pygame.K_d)
        for _ in range(30):
            self.player.update(inp, self.room)
        self.assertGreater(self.player.x, start_x + 40)
        self.assertGreater(self.player.vx, 0)
        self.assertEqual(self.player.facing, 1)

    def test_wall_blocks_horizontal_movement(self) -> None:
        self.room.solids.append(pygame.Rect(700, 300, 40, 300))
        settle(self.player, self.room)
        inp = FakeInput()
        inp.held.add(pygame.K_d)
        for _ in range(120):
            self.player.update(inp, self.room)
        self.assertLessEqual(self.player.rect.right, 700)


class PlayerCombatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.room = FakeRoom()
        self.player = make_player()
        settle(self.player, self.room)
        self.player.invuln = 0

    def _enemy(self, x: int = 720) -> DummyEnemy:
        return DummyEnemy(x)

    def test_roll_grants_invulnerability(self) -> None:
        inp = FakeInput()
        inp.pressed.add(pygame.K_LSHIFT)
        self.player.update(inp, self.room)
        self.assertEqual(self.player.action, "roll")
        self.assertGreater(self.player.roll_timer, 0)
        result = self.player.take_attack(
            self._enemy(), ATTACKS["horizontal_slash"], 20, 1
        )
        self.assertEqual(result, "dodged")
        self.assertEqual(self.player.hearts, self.player.max_hearts)

    def test_guard_blocks_damage_and_spends_stamina(self) -> None:
        self.player.blocking = True
        self.player.stamina = 100.0
        before = self.player.hearts
        result = self.player.take_attack(
            self._enemy(), ATTACKS["horizontal_slash"], 0, 1
        )
        self.assertEqual(result, "block")
        self.assertEqual(self.player.hearts, before)
        self.assertLess(self.player.stamina, 100.0)

    def test_low_stamina_guard_break_hurts(self) -> None:
        self.player.blocking = True
        self.player.stamina = 4.0
        before = self.player.hearts
        result = self.player.take_attack(
            self._enemy(), ATTACKS["horizontal_slash"], 0, 1
        )
        self.assertEqual(result, "guardbreak")
        self.assertEqual(self.player.hearts, before - 1)
        self.assertEqual(self.player.action, "hurt")

    def test_parry_window_stuns_attacker(self) -> None:
        enemy = self._enemy()
        self.player.parry_buffer = int(PLAYER["parry"]["buffer_frames"])
        self.player.parry_cd = 0
        atk = ATTACKS["horizontal_slash"]
        elapsed = atk["parry"]["start"] + 1
        result = self.player.take_attack(enemy, atk, elapsed, 1)
        self.assertEqual(result, "parry")
        self.assertEqual(enemy.parried, False)
        self.assertEqual(self.player.stats_parries, 1)
        self.assertEqual(self.player.hearts, self.player.max_hearts)

    def test_perfect_parry_is_flagged(self) -> None:
        enemy = self._enemy()
        self.player.parry_buffer = int(PLAYER["parry"]["buffer_frames"])
        self.player.parry_cd = 0
        atk = ATTACKS["horizontal_slash"]
        result = self.player.take_attack(enemy, atk, atk["parry"]["perfect"], 1)
        self.assertEqual(result, "perfect")
        self.assertEqual(enemy.parried, True)
        self.assertEqual(self.player.stats_perfect, 1)

    def test_unparryable_attack_hits_even_when_guarding_low(self) -> None:
        self.player.parry_buffer = 0
        self.player.blocking = False
        before = self.player.hearts
        result = self.player.take_attack(
            self._enemy(), ATTACKS["aimed_shot"], 0, 1
        )
        self.assertEqual(result, "hit")
        self.assertEqual(self.player.hearts, before - 1)

    def test_attack_reaches_enemy_in_front(self) -> None:
        inp = FakeInput()
        inp.pressed.add(pygame.K_j)
        self.player.update(inp, self.room)
        self.assertEqual(self.player.action, "attack")
        inp.clear()
        hit = False
        for _ in range(20):
            self.player.update(inp, self.room)
            ar = self.player.attack_rect()
            if ar is not None and ar.colliderect(pygame.Rect(660, 450, 60, 96)):
                hit = True
                break
        self.assertTrue(hit)


class EnemyStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.room = FakeRoom()
        self.target = DummyTarget(700)
        self.enemy = Enemy(
            "guard", 760, 600, [700, 820], FakeAssets(), FakeAudio(), FakeFX()
        )
        self.projectiles: list = []

    def test_enemy_alerts_then_approaches(self) -> None:
        # Keep the player outside attack range so the guard must approach.
        self.target.x = 400
        self.target.rect.centerx = 400
        self.enemy.update(self.room, self.target, self.projectiles)
        self.assertEqual(self.enemy.state, "alert")
        for _ in range(int(self.enemy.cfg["alert_frames"]) + 2):
            self.enemy.update(self.room, self.target, self.projectiles)
        self.assertEqual(self.enemy.state, "approach")

    def test_enemy_starts_an_attack_in_range(self) -> None:
        self.enemy.change_state("approach")
        self.enemy.cd = 0
        self.target.x = int(self.enemy.centerx + 70)
        self.target.rect.centerx = self.target.x
        for _ in range(4):
            self.enemy.update(self.room, self.target, self.projectiles)
            if self.enemy.attack is not None:
                break
        self.assertIsNotNone(self.enemy.attack)
        self.assertIn(self.enemy.state, ("windup", "active", "recovery"))

    def test_parry_stuns_enemy(self) -> None:
        self.enemy.change_state("windup")
        self.enemy.attack = ATTACKS["horizontal_slash"]
        self.enemy.on_parried(False)
        self.assertEqual(self.enemy.state, "stunned")
        self.assertGreater(self.enemy.stun_timer, 0)
        self.assertIsNone(self.enemy.attack)

    def test_enemy_dies_and_is_removed(self) -> None:
        self.enemy.hp = 1
        self.enemy.hurt(1, 100, self.enemy.centerx - 30)
        self.assertTrue(self.enemy.dead)
        for _ in range(130):
            self.enemy.update(self.room, self.target, self.projectiles)
        self.assertTrue(self.enemy.removed)

    def test_ranged_enemy_creates_projectile(self) -> None:
        archer = Enemy("archer", 760, 600, [700, 820], FakeAssets(), FakeAudio(), FakeFX())
        archer.change_state("approach")
        archer.cd = 0
        self.target.x = int(archer.centerx + 300)
        self.target.rect.centerx = self.target.x
        for _ in range(60):
            archer.update(self.room, self.target, self.projectiles)
            if self.projectiles:
                break
        self.assertTrue(self.projectiles)
        self.assertEqual(self.projectiles[0].kind, "arrow")


class GameFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def _game(self):
        from game.game import Game

        return Game(pygame.display.get_surface())

    def test_run_state_timer_and_death_penalty(self) -> None:
        game = self._game()
        game.start_run()
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.room_index, 0)
        self.assertAlmostEqual(game.time_left, float(TIMER["start_seconds"]))
        self.assertTrue(game.room.enemies)

        # Death costs time, refills hearts and resets the current room.
        game.time_left = 120.0
        game.player.hearts = 1
        game._respawn_after_death()
        self.assertEqual(game.deaths, 1)
        self.assertAlmostEqual(game.time_left, 100.0)
        self.assertEqual(game.player.hearts, game.player.max_hearts)
        self.assertTrue(all(not e.dead for e in game.room.enemies))

        # Timer expiry ends the run.
        game.time_left = 0.01
        game.update()
        self.assertEqual(game.state, "game_over")

    def test_entering_room_rebuilds_enemies(self) -> None:
        game = self._game()
        game.start_run()
        game._enter_room(2)
        self.assertEqual(game.room_index, 2)
        expected = len(game.room.data.get("enemies", []))
        self.assertEqual(len(game.room.enemies), expected)
        self.assertEqual(game.player.spawn[0], game.room.spawn[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
