# Arabian Warrior — Pygame Sprite Pack

Extracted from the supplied transparent 1536×1024 sprite atlas.

## Animation folders
- `idle/` — 8 frames
- `run/` — 10 frames
- `jump/` — 9 frames
- `slide/` — 6 frames
- `roll/` — 8 frames
- `die/` — 5 frames
- `attack_sword/` — 8 frames
- `hurt/` — 7 frames

Also includes `extras/` (portrait and two back-facing poses), `preview.png`, and `metadata.json`.
Every frame is a transparent RGBA PNG. Original crop dimensions are preserved with a small margin.

## Pygame loader
```python
from pathlib import Path
import pygame

ASSET_DIR = Path("assets/arabian_warrior")

def load_animation(name, size=(112, 112)):
    frames = []
    for path in sorted((ASSET_DIR / name).glob("*.png")):
        image = pygame.image.load(path).convert_alpha()
        if size:
            image = pygame.transform.scale(image, size)
        frames.append(image)
    return frames

animations = {
    name: load_animation(name)
    for name in ("idle", "run", "jump", "slide", "roll",
                 "die", "attack_sword", "hurt")
}

# frame_index = (pygame.time.get_ticks() // 100) % len(animations["run"])
# screen.blit(animations["run"][frame_index], player_rect)
```

Use a consistent in-game scale and align frames to a shared player anchor/feet position for stable animation.
