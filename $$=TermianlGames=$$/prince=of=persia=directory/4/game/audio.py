"""Procedural audio: every sound and the ambient loop is synthesized at boot.

No external audio files are required.  If the mixer cannot start (headless CI,
missing audio device) the whole module degrades to silent no-ops.
"""
from __future__ import annotations

import math
import random
from array import array

import pygame

from .utils import clamp

RATE = 22050


def _sine(t: float, freq: float) -> float:
    return math.sin(math.tau * freq * t)


def _saw(t: float, freq: float) -> float:
    return 2.0 * ((t * freq) % 1.0) - 1.0


def _env(t: float, dur: float, attack: float = 0.005, power: float = 3.0) -> float:
    if t < 0 or t > dur:
        return 0.0
    a = min(1.0, t / max(attack, 1e-6))
    return a * (1.0 - t / dur) ** power


def _noise_burst(dur: float, volume: float, colour: float = 0.55) -> list[float]:
    rng = random.Random(9182)
    n = int(RATE * dur)
    out = [0.0] * n
    low = 0.0
    for i in range(n):
        t = i / RATE
        white = rng.uniform(-1.0, 1.0)
        low = low * colour + white * (1.0 - colour)
        out[i] = low * _env(t, dur, 0.002, 2.2) * volume
    return out


def _tone_sweep(dur: float, f0: float, f1: float, volume: float, power: float = 2.4) -> list[float]:
    n = int(RATE * dur)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / RATE
        f = f0 + (f1 - f0) * (t / dur)
        phase += math.tau * f / RATE
        out[i] = math.sin(phase) * _env(t, dur, 0.003, power) * volume
    return out


def _mix(*tracks: list[float]) -> list[float]:
    n = max((len(t) for t in tracks), default=0)
    out = [0.0] * n
    for track in tracks:
        for i, v in enumerate(track):
            out[i] += v
    return out


def _note(freq: float, dur: float, volume: float, power: float = 3.0, harmonic: float = 0.25) -> list[float]:
    n = int(RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        e = _env(t, dur, 0.004, power)
        out[i] = (math.sin(math.tau * freq * t) + harmonic * math.sin(math.tau * freq * 2.01 * t)) * e * volume
    return out


class Audio:
    def __init__(self) -> None:
        self.ok = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.music: pygame.mixer.Sound | None = None
        self.music_channel: pygame.mixer.Channel | None = None
        try:
            pygame.mixer.init(frequency=RATE, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(24)
            self.ok = True
        except pygame.error:
            self.ok = False
            return
        self._build_sounds()
        self._build_music()
        self.music_channel = pygame.mixer.Channel(23)
        if self.music is not None:
            try:
                self.music_channel = self.music.play(loops=-1, fade_ms=1800)
            except (TypeError, pygame.error):
                self.music_channel = self.music.play(loops=-1)
            if self.music_channel is not None:
                self.music_channel.set_volume(0.34)

    # ------------------------------------------------------------------
    def _sound(self, samples: list[float], volume: float) -> pygame.mixer.Sound:
        buf = array("h")
        for s in samples:
            v = int(clamp(s * volume, -1.0, 1.0) * 32767)
            buf.append(v)
            buf.append(v)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _add(self, name: str, samples: list[float], volume: float = 0.55) -> None:
        self.sounds[name] = self._sound(samples, volume)

    def _build_sounds(self) -> None:
        # Movement
        self._add("jump", _tone_sweep(0.12, 280, 660, 0.30), 0.55)
        self._add("land", _mix(_tone_sweep(0.09, 120, 60, 0.38), _noise_burst(0.08, 0.20)), 0.55)
        self._add("roll", _mix(_noise_burst(0.18, 0.16, 0.7), _tone_sweep(0.14, 180, 90, 0.14)), 0.45)

        # Blades
        self._add("slash", _mix(_noise_burst(0.13, 0.30, 0.35), _tone_sweep(0.11, 1300, 320, 0.10)), 0.55)
        self._add("thrust", _mix(_noise_burst(0.11, 0.25, 0.25), _tone_sweep(0.10, 1800, 600, 0.08)), 0.55)
        self._add("whoosh_heavy", _mix(_noise_burst(0.22, 0.36, 0.55), _tone_sweep(0.2, 220, 80, 0.16)), 0.55)
        self._add("whoosh_mid", _mix(_noise_burst(0.16, 0.28, 0.45), _tone_sweep(0.15, 320, 120, 0.12)), 0.55)
        self._add("whoosh_sharp", _mix(_noise_burst(0.13, 0.25, 0.30), _tone_sweep(0.12, 900, 260, 0.09)), 0.55)
        self._add("thrust_whoosh", _mix(_noise_burst(0.12, 0.22, 0.28), _tone_sweep(0.11, 1200, 400, 0.09)), 0.55)
        self._add("bow_draw", _tone_sweep(0.30, 180, 420, 0.12, 1.5), 0.5)
        self._add("arrow", _mix(_noise_burst(0.12, 0.16, 0.2), _tone_sweep(0.1, 900, 1500, 0.06)), 0.45)
        self._add("sand_wave", _mix(_noise_burst(0.42, 0.30, 0.75), _tone_sweep(0.38, 140, 70, 0.20)), 0.6)

        # Impacts
        self._add("hit", _mix(_tone_sweep(0.10, 140, 60, 0.42), _noise_burst(0.12, 0.30, 0.4)), 0.6)
        self._add("hurt", _mix(_tone_sweep(0.24, 180, 70, 0.36), _noise_burst(0.18, 0.18)), 0.6)
        self._add("block", _mix(_note(392, 0.24, 0.20, 5.0), _note(587, 0.22, 0.15, 5.5), _noise_burst(0.10, 0.16, 0.2)), 0.55)
        self._add("parry", _mix(_note(880, 0.42, 0.26, 4.5), _note(1318, 0.34, 0.19, 5.0), _note(1976, 0.26, 0.12, 6.0), _noise_burst(0.14, 0.16, 0.15)), 0.6)
        self._add("perfect", _mix(_note(1046, 0.55, 0.28, 4.0), _note(1568, 0.46, 0.20, 4.5), _note(2093, 0.36, 0.16, 5.5), _note(2637, 0.28, 0.10, 6.5)), 0.6)
        self._add("guard_break", _mix(_tone_sweep(0.28, 260, 80, 0.36), _noise_burst(0.24, 0.26, 0.3)), 0.6)

        # World
        self._add("pickup", _mix(_note(660, 0.16, 0.18), _note(880, 0.2, 0.16), _note(1320, 0.26, 0.12)), 0.5)
        self._add("shard", _mix(_note(1046, 0.22, 0.16), _note(1568, 0.26, 0.13), _note(2093, 0.32, 0.1)), 0.5)
        self._add("jar", _mix(_noise_burst(0.18, 0.30, 0.5), _note(240, 0.15, 0.10, 6.0)), 0.55)
        self._add("door", _mix(_noise_burst(0.85, 0.24, 0.85), _tone_sweep(0.8, 90, 45, 0.20)), 0.55)
        self._add("alert", _mix(_note(523, 0.16, 0.18, 2.0), _note(392, 0.3, 0.16, 2.4)), 0.5)
        self._add("death", _mix(_tone_sweep(0.9, 220, 70, 0.32), _noise_burst(0.7, 0.14, 0.8)), 0.6)
        self._add("boss_roar", _mix(_tone_sweep(0.9, 90, 45, 0.42), _noise_burst(0.8, 0.30, 0.88)), 0.6)
        self._add("victory", _mix(_note(523, 0.5, 0.18), _note(659, 0.55, 0.18), _note(784, 0.6, 0.18), _note(1046, 0.9, 0.20)), 0.55)
        self._add("spike", _mix(_noise_burst(0.1, 0.26, 0.3), _note(880, 0.08, 0.12, 8.0)), 0.5)
        self._add("player_die", _mix(_tone_sweep(1.1, 200, 50, 0.34), _noise_burst(0.8, 0.16, 0.75)), 0.6)

    def _build_music(self) -> None:
        duration = 12.0
        n = int(RATE * duration)
        rng = random.Random(77)
        out = [0.0] * n

        # Perfectly loopable integer-cycle drone.
        drones = ((888, 0.075), (1332, 0.038), (1776, 0.022), (2664, 0.012))
        for cycles, amp in drones:
            freq = cycles / duration
            for i in range(n):
                t = i / RATE
                lfo = 0.82 + 0.18 * math.sin(math.tau * (2 / duration) * t + cycles * 0.001)
                out[i] += math.sin(math.tau * freq * t) * amp * lfo

        # A handful of plucked notes from a D minor-ish scale.
        notes = [
            (0.35, 293.66, 0.15), (2.15, 349.23, 0.12), (3.6, 440.0, 0.14),
            (5.4, 392.0, 0.11), (7.2, 349.23, 0.13), (8.8, 293.66, 0.14),
            (10.4, 440.0, 0.10),
        ]
        for start, freq, amp in notes:
            begin = int(start * RATE)
            length = min(int(RATE * 1.7), n - begin)
            for j in range(length):
                t = j / RATE
                e = (1.0 - t / 1.7) ** 3.2
                s = (
                    math.sin(math.tau * freq * t)
                    + 0.35 * math.sin(math.tau * freq * 2.0 * t)
                    + 0.14 * math.sin(math.tau * freq * 3.01 * t)
                )
                out[begin + j] += s * amp * e

        # Very quiet brushed percussion every other beat.
        for start in (1.0, 4.2, 7.4, 10.6):
            begin = int(start * RATE)
            for j in range(int(RATE * 0.16)):
                idx = begin + j
                if idx >= n:
                    break
                e = (1.0 - j / (RATE * 0.16)) ** 4
                out[idx] += rng.uniform(-1, 1) * 0.018 * e

        peak = max(0.0001, max(abs(v) for v in out))
        scale = 0.55 / peak
        buf = array("h")
        for s in out:
            v = int(clamp(s * scale, -1.0, 1.0) * 32767)
            buf.append(v)
            buf.append(v)
        self.music = pygame.mixer.Sound(buffer=buf.tobytes())

    # ------------------------------------------------------------------
    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.ok or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        ch = pygame.mixer.find_channel(True)
        if ch is not None:
            ch.set_volume(clamp(volume, 0.0, 1.0) * 0.92)
            ch.play(snd)

    def _fade_music(self, volume: float, ms: int = 900) -> None:
        if self.music_channel is not None and not self.muted:
            self.music_channel.set_volume(volume)

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.music_channel is not None:
            self.music_channel.set_volume(0.0 if self.muted else 0.34)
        return self.muted

    def set_boss_mode(self, on: bool) -> None:
        pass
