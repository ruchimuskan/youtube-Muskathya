"""100% original synthesized WAV sound effects for Detective Mystery Shorts."""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


def _write_wav(path: Path, samples: list[float], sample_rate: int = 24000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        raw = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            raw.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(raw))
    return path


def synthesize_countdown_tick_wav(out: Path, seconds: int = 5, sample_rate: int = 24000) -> Path:
    """Crisp mechanical clock tick every 1.0s + rising suspense pulse + final chime."""
    total = int(seconds * sample_rate)
    buf = [0.0] * total
    for sec in range(seconds):
        start = int(sec * sample_rate)
        # Sharp percussive tick (two harmonics + short decay)
        tick_len = int(0.09 * sample_rate)
        freq = 1200.0 if sec % 2 == 0 else 950.0
        for i in range(tick_len):
            idx = start + i
            if idx >= total:
                break
            t = i / sample_rate
            env = math.exp(-t * 48.0)
            buf[idx] += 0.55 * env * (math.sin(2 * math.pi * freq * t) + 0.4 * math.sin(2 * math.pi * freq * 2.1 * t))
        # Subtle low suspense heartbeat thud on each second
        thud_len = int(0.25 * sample_rate)
        for i in range(thud_len):
            idx = start + i
            if idx >= total:
                break
            t = i / sample_rate
            env = math.exp(-t * 14.0)
            buf[idx] += 0.35 * env * math.sin(2 * math.pi * (68.0 - 15.0 * t) * t)
    return _write_wav(out, buf, sample_rate)


def synthesize_impact_wav(out: Path, duration: float = 0.85, sample_rate: int = 24000) -> Path:
    """Dramatic low cinematic boom for opening hook or clue reveal."""
    n = int(duration * sample_rate)
    rng = random.Random(42)
    buf: list[float] = []
    for i in range(n):
        t = i / sample_rate
        env = math.exp(-t * 4.5)
        sub = math.sin(2 * math.pi * (85.0 * math.exp(-t * 2.2) + 32.0) * t)
        shimmer = 0.15 * rng.uniform(-1.0, 1.0) * math.exp(-t * 14.0)
        buf.append(0.60 * env * sub + shimmer)
    return _write_wav(out, buf, sample_rate)


def synthesize_mystery_reveal_wav(out: Path, duration: float = 1.2, sample_rate: int = 24000) -> Path:
    """Suspenseful mystery chord chime for ending / answer reveal."""
    n = int(duration * sample_rate)
    freqs = (293.66, 349.23, 440.0, 554.37)  # D minor add#7 suspense chime
    buf: list[float] = []
    for i in range(n):
        t = i / sample_rate
        env = min(1.0, t * 25.0) * math.exp(-t * 2.4)
        val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
        buf.append(0.45 * env * val)
    return _write_wav(out, buf, sample_rate)


def synthesize_door_creak_wav(out: Path, duration: float = 0.5, sample_rate: int = 24000) -> Path:
    """Short eerie metallic sting for suspect transition."""
    n = int(duration * sample_rate)
    buf: list[float] = []
    for i in range(n):
        t = i / sample_rate
        env = math.sin(math.pi * min(1.0, t / duration)) * math.exp(-t * 3.0)
        freq = 410.0 + 90.0 * math.sin(2 * math.pi * 6.0 * t)
        buf.append(0.28 * env * math.sin(2 * math.pi * freq * t))
    return _write_wav(out, buf, sample_rate)


def synthesize_investigation_bed_wav(out: Path, duration: float = 12.0, sample_rate: int = 24000) -> Path:
    """Original low-volume tense detective investigation pulse loop (no copyright)."""
    n = int(duration * sample_rate)
    buf: list[float] = []
    for i in range(n):
        t = i / sample_rate
        beat = (t % 0.5)
        pulse = math.exp(-beat * 12.0) * 0.25 * math.sin(2 * math.pi * 110.0 * beat)
        drone = 0.14 * math.sin(2 * math.pi * 73.42 * t) + 0.08 * math.sin(2 * math.pi * 146.83 * t)
        shimmer = 0.04 * math.sin(2 * math.pi * 440.0 * t) * (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t))
        buf.append(pulse + drone + shimmer)
    return _write_wav(out, buf, sample_rate)
