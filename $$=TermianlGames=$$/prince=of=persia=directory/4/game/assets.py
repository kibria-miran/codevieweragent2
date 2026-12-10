"""Sprite loading, tinting, white-flash copies and animation playback."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pygame

from .settings import SPRITE_DIR
from .utils import clamp

ANIM_DIRS = {
    "idle": "idle",
    "run": "run",
    "jump": "jump",
    "slide": "slide",
    "roll": "roll",
    "die": "die",
    "attack": "attack_sword",
    "hurt": "hurt",
}

ANIM_FPS = {
    "idle": 7.5,
    "run": 16.0,
    "jump": 11.0,
    "slide": 13.0,
    "roll": 17.0,
    "die": 6.2,
    "attack": 21.0,
    "hurt": 11.5,
}

ANIM_LOOP = {
    "idle": True,
    "run": True,
    "jump": True,
    "slide": False,
    "roll": False,
    "die": False,
    "attack": False,
    "hurt": False,
}

ANCHOR = {
    "idle": 0.5,
    "run": 0.5,
    "jump": 0.5,
    "slide": 0.45,
    "roll": 0.5,
    "die": 0.5,
    "attack": 0.35,
    "hurt": 0.5,
}

BASE_HEIGHT = 139.0


@dataclass
class Clip:
    name: str
    right: list[pygame.Surface]
    left: list[pygame.Surface]
    white_right: list[pygame.Surface]
    white_left: list[pygame.Surface]
    anchor: float
    fps: float
    loop: bool
    height: int = 0

    @property
    def frames(self) -> int:
        return len(self.right)

    def index_at(self, clock_frames: int) -> int:
        raw = int(clock_frames * self.fps / 60.0)
        if self.loop:
            return raw % len(self.right)
        return min(raw, len(self.right) - 1)

    def image(self, clock_frames: int, facing: int, white: bool = False) -> pygame.Surface:
        idx = self.index_at(clock_frames)
        if facing >= 0:
            return (self.white_right if white else self.right)[idx]
        return (self.white_left if white else self.left)[idx]


class Animator:
    """Tracks the current clip and its frame clock."""

    def __init__(self, clips: dict[str, Clip], start: str = "idle") -> None:
        self.clips = clips
        self.current = start
        self.clock = 0

    def play(self, name: str, restart: bool = False) -> None:
        if name not in self.clips:
            name = "idle"
        if name != self.current or restart:
            self.current = name
            self.clock = 0

    def tick(self) -> None:
        self.clock += 1

    @property
    def clip(self) -> Clip:
        return self.clips[self.current]

    def image(self, facing: int, white: bool = False) -> pygame.Surface:
        return self.clip.image(self.clock, facing, white)

    def finished(self) -> bool:
        clip = self.clip
        return (not clip.loop) and clip.index_at(self.clock) >= clip.frames - 1


def _tint_surface(surface: pygame.Surface, tint: tuple[int, int, int]) -> pygame.Surface:
    copy = surface.copy()
    copy.fill((*tint, 255), special_flags=pygame.BLEND_RGB_MULT)
    return copy


def _white_surface(surface: pygame.Surface) -> pygame.Surface:
    copy = surface.copy()
    copy.fill((255, 246, 224, 255), special_flags=pygame.BLEND_RGB_MAX)
    return copy


class AssetStore:
    def __init__(self, target_height: float = 148.0) -> None:
        self.target_height = target_height
        self.base = self._load_character(target_height, None)
        self._tint_cache: dict[tuple[int, int, int], dict[str, Clip]] = {}
        self.portrait = self._load_portrait()

    # ------------------------------------------------------------------
    def _load_frames(self, anim: str, height: float) -> list[pygame.Surface]:
        folder = SPRITE_DIR / ANIM_DIRS[anim]
        factor = height / BASE_HEIGHT
        frames: list[pygame.Surface] = []
        for path in sorted(folder.glob("*.png")):
            img = pygame.image.load(str(path)).convert_alpha()
            size = (max(1, round(img.get_width() * factor)), max(1, round(img.get_height() * factor)))
            img = pygame.transform.smoothscale(img, size)
            frames.append(img)
        if not frames:
            fallback = pygame.Surface((60, int(height)), pygame.SRCALPHA)
            pygame.draw.rect(fallback, (180, 80, 80), fallback.get_rect(), border_radius=8)
            frames = [fallback]
        return frames

    def _load_character(self, height: float, tint: tuple[int, int, int] | None) -> dict[str, Clip]:
        clips: dict[str, Clip] = {}
        for anim in ANIM_DIRS:
            frames = self._load_frames(anim, height)
            if tint is not None:
                frames = [_tint_surface(f, tint) for f in frames]
            white = [_white_surface(f) for f in frames]
            left = [pygame.transform.flip(f, True, False) for f in frames]
            white_left = [pygame.transform.flip(f, True, False) for f in white]
            clips[anim] = Clip(
                name=anim,
                right=frames,
                left=left,
                white_right=white,
                white_left=white_left,
                anchor=ANCHOR[anim],
                fps=ANIM_FPS[anim],
                loop=ANIM_LOOP[anim],
                height=int(height),
            )
        return clips

    def character(self, height: float, tint: tuple[int, int, int] | None) -> dict[str, Clip]:
        if tint is None:
            if abs(height - self.target_height) < 0.1:
                return self.base
            return self._load_character(height, None)
        key = (tint[0], tint[1], tint[2])
        if key not in self._tint_cache:
            self._tint_cache[key] = self._load_character(height, tint)
        return self._tint_cache[key]

    def _load_portrait(self) -> pygame.Surface | None:
        path = SPRITE_DIR / "extras" / "character_portrait.png"
        if not path.exists():
            return None
        img = pygame.image.load(str(path)).convert_alpha()
        # remove the three colour swatches baked into the top-left corner
        img.fill((0, 0, 0, 0), pygame.Rect(0, 0, 33, 82))
        crop = img.subsurface(pygame.Rect(0, 0, 160, 150)).copy()
        return pygame.transform.smoothscale(crop, (300, 281))

    @staticmethod
    def draw_character(
        surface: pygame.Surface,
        clip: Clip,
        clock: int,
        x: float,
        feet_y: float,
        facing: int,
        *,
        white: bool = False,
        alpha: int = 255,
    ) -> pygame.Rect:
        img = clip.image(clock, facing, white)
        if alpha < 255:
            img = img.copy()
            img.set_alpha(alpha)
        w, h = img.get_size()
        anchor = clip.anchor if facing >= 0 else 1.0 - clip.anchor
        dx = int(round(x - w * anchor))
        dy = int(round(feet_y - h))
        surface.blit(img, (dx, dy))
        return pygame.Rect(dx, dy, w, h)


def clamp_anim_index(value: int, length: int) -> int:
    return int(clamp(value, 0, max(0, length - 1)))
