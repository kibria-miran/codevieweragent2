# Sandglass Prince

A compact, fully playable action-platformer built with Pygame. You are the
prince of a palace whose hourglass the Vizier has broken. Fight through five
rooms of guards, swordsmen and archers, then face the Vizier before the last
grain of sand falls.

Everything is generated in code: the palace rooms are painted procedurally and
the soundtrack and sound effects are synthesized at boot. The only art assets
are the bundled Arabian warrior sprite frames.

![Sandglass Prince title screen](docs/title.png)

## Quick start

```bash
python3 -m pip install -r requirements.txt
python3 main.py
# or
./run.sh
```

Requires Python 3.10+ and Pygame 2.5+ (tested with Pygame 2.6.1 on Python
3.14). The window is 1280×720 at a fixed 60 updates per second.

## Controls

| Action | Keys |
| --- | --- |
| Move | `A` / `D` or arrow keys |
| Jump (variable height) | `W`, `Space` or `Up` |
| Roll (invulnerable) | `Shift` |
| Slash | `J` |
| Thrust (costs stamina) | `L` |
| Guard (hold) / Parry (tap) | `K` |
| Pause | `Esc` |
| Mute | `M` |
| Debug overlay | `F1` |
| God mode | `F2` |
| Skip room | `F3` |
| Heal | `F4` |

## How it plays

- **The hour** starts at four minutes and drains in real time. Reaching zero
  ends the run.
- **Sand-drop hearts** are your health. Dying costs 20 seconds and restarts the
  current room; you keep your progress but the clock does not forgive.
- **Stamina** powers thrusts and guards. Guarding a hit spends stamina; run out
  and your guard breaks. Stamina regenerates after a short delay.
- **Parrying** is a tap of `K` timed inside an enemy's parry window. A parry
  stuns the attacker; a perfect parry stuns longer and refunds stamina. Enemy
  attacks and their windows are data-driven in `data/config.json`.
- **Rolling** grants brief invulnerability, useful for spike traps and
  unblockable attacks.
- **Jars** hide healing and sand shards. Shards add 25 seconds to the clock.
- **Doors** open when a room is cleared. The final door leads to the Vizier;
  defeating him wins the run.
- Best time and death count are stored in `save.json` (set
  `SANDGLASS_NO_SAVE=1` to disable writing).

![The Vizier's throne room](docs/boss-room.png)

## Project layout

```
main.py              Entry point and window setup
game/
  game.py            Fixed-timestep loop, rooms, combat resolution, screens
  player.py          Movement, jumping, roll, slash/thrust, guard/parry
  enemy.py           Data-driven AI state machine and boss phases
  projectile.py      Arrows and sand waves
  level.py           Room geometry, doors, spikes, jars, pickups, torches
  background.py      Procedural palace backgrounds and palettes
  ui.py              Title, HUD, pause, game over and victory screens
  assets.py          Sprite loading, tinting, portraits, animation clips
  audio.py           Procedural SFX and ambient score
  fx.py              Particles, shake, hitstop, flashes
  input.py           Per-frame input snapshot
  settings.py        Constants and JSON config loading
  utils.py           Small drawing and math helpers
data/
  config.json        Player, enemy, attack and timer tuning
  level.json         Five room layouts, spawns, traps and props
assets/sprites/      Arabian warrior animation frames and portrait
tests/test_core.py   Headless unit tests for movement and combat
tools/screenshots.py Render the title and every room to PNG
tools/smoke.py       Full headless run through all rooms and screens
```

## Development

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

Run the end-to-end headless smoke test (rooms, door transition, death, game
over, victory):

```bash
python3 tools/smoke.py
```

Regenerate visual reference screenshots into `/tmp/opencode`:

```bash
python3 tools/screenshots.py /tmp/opencode
```

Both scripts force SDL's dummy video and audio drivers, so they work over SSH
and in CI. `SANDGLASS_NO_SAVE=1` is set for these tools so runs never touch
your save file.
