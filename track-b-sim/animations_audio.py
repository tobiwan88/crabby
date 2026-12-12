"""Synthesize the 100 BPM soundtrack for the demo video (numpy only, no samples).

    .venv/bin/python track-b-sim/animations_audio.py   ->  track-a-cad/out/demo_audio.wav

Sections follow the bar grid of animations_demo.py: soft plucks on the title words, a riser into
one beat of silence, the drop on the dance (31.2 s), a calmer RL bed and a bell on the end card.
"""

import wave
from pathlib import Path

import numpy as np

SR = 44100
BEAT = 0.6
LEN = 50.4
OUT = Path(__file__).resolve().parents[1] / "track-a-cad/out/demo_audio.wav"
rng = np.random.default_rng(7)
L = np.zeros(int(SR * (LEN + 0.5)), np.float32)
R = np.zeros_like(L)


def put(sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i < 0 or i >= len(L):
        return
    n = min(len(sig), len(L) - i)
    gl, gr = gain * (1 - max(pan, 0)), gain * (1 + min(pan, 0))
    L[i : i + n] += sig[:n] * gl
    R[i : i + n] += sig[:n] * gr


def tt(d):
    return np.arange(int(SR * d), dtype=np.float32) / SR


def hz(semi):
    return 261.63 * 2 ** (semi / 12)


PENT = [0, 2, 4, 7, 9]  # C major pentatonic


def note(deg, octv=0):
    return PENT[deg % 5] + 12 * (deg // 5 + octv)


def pluck(f, d=0.5, bright=1.0):
    t = tt(d)
    env = np.exp(-t * 7.5)
    mod = np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 14) * 2.2 * bright
    return (np.sin(2 * np.pi * f * t + mod) * env).astype(np.float32)


def marimba(f, d=0.6):
    t = tt(d)
    return ((np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 30)) * np.exp(-t * 9)).astype(np.float32)


def bell(f, d=2.6):
    t = tt(d)
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec) for r, a, dec in ((1, 1, 1.8), (2.76, 0.5, 2.6), (5.4, 0.25, 4.0), (8.93, 0.12, 6.0)))
    return (s * 0.5).astype(np.float32)


def kick(d=0.32):
    t = tt(d)
    f = 48 + 90 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 11) * 1.2 + np.sin(ph * 2) * np.exp(-t * 40) * 0.2).astype(np.float32)


def hat(d=0.07, g=0.5):
    n = rng.standard_normal(int(SR * d)).astype(np.float32)
    n = np.diff(n, prepend=0)
    return n * np.exp(-tt(d) * 60) * g


def clap(d=0.22):
    n = rng.standard_normal(int(SR * d)).astype(np.float32)
    n = np.diff(n, prepend=0)
    t = tt(d)
    env = np.exp(-t * 22) + 0.7 * np.exp(-((t - 0.012) ** 2) * 9e3) + 0.5 * np.exp(-((t - 0.024) ** 2) * 9e3)
    return n * env * 0.35


def bass(f, d=0.5):
    t = tt(d)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2 * t) + 0.15 * np.sin(2 * np.pi * f * 3 * t)
    return (s * np.minimum(t * 120, 1) * np.exp(-t * 4.2)).astype(np.float32)


def whoosh(d, up=True, g=0.4):
    n = rng.standard_normal(int(SR * d)).astype(np.float32)
    k = 8 + int(60 * np.linspace(1, 0.1, len(n))[0])
    sm = np.convolve(n, np.ones(k) / k, mode="same")
    t = np.linspace(0, 1, len(n))
    env = np.sin(np.pi * (t if up else t[::-1]) ** (2 if up else 0.5)) ** 2
    return (np.diff(sm, prepend=0) * 8 + sm) * env * g


def riser(d):
    t = tt(d)
    x = t / d
    f = 180 * (1 + 9 * x**2)
    ph = 2 * np.pi * np.cumsum(f) / SR
    n = rng.standard_normal(len(t)).astype(np.float32)
    n = np.diff(n, prepend=0)
    return (np.sin(ph) * 0.35 + n * 0.3) * x**1.6


b = lambda bar, beat=0: (bar * 4 + beat) * BEAT  # time of beat `beat` (0-based) in bar `bar`

def drop(DROP):
    """The 16-beat dance section starting at DROP seconds."""
    put(kick(0.5), DROP, 1.2)
    put(bell(hz(7)), DROP, 0.4)
    prog = [0, -3, -5, -7]  # C A-ish F G walk in pentatonic land
    for beat in range(16):
        tm = DROP + beat * BEAT
        put(kick(), tm, 0.95)
        put(hat(0.06, 0.55), tm + BEAT / 2, 0.55)
        if beat % 2 == 1:
            put(clap(), tm, 0.5)
        root = [-24, -27, -29, -31][beat // 4] if True else -24
        put(bass(hz(root), 0.5), tm, 0.62)
        put(bass(hz(root), 0.4), tm + 0.75 * BEAT, 0.4)
        for s in range(4):
            deg = [0, 4, 2, 7, 4, 9, 7, 4][(beat * 4 + s) % 8] + (3 if beat >= 8 else 0)
            put(marimba(hz(note(deg, 1)), 0.35), tm + s * BEAT / 4, 0.17, pan=0.4 if s % 2 else -0.4)
    for beat in (8.0, 13.0, 16.0):  # sparkles
        tm = DROP + (beat - 1) * BEAT
        for i, deg in enumerate((9, 11, 14, 16)):
            put(pluck(hz(note(deg, 1)), 0.5, 1.4), tm + i * 0.05, 0.28, pan=-0.5 + i / 3)
    for beat in (9.0, 11.0, 12.0):  # hearts
        put(bell(hz(19), 1.2), DROP + (beat - 1) * BEAT, 0.22)


def full():
    # ---- intro: blink pluck, title words
    put(marimba(hz(note(7)), 0.8), 1.2, 0.35)
    for i, deg in enumerate((2, 4, 7)):  # "built" "by" "AI,"
        put(pluck(hz(note(deg)), 0.7), 2.4 + i * BEAT, 0.5, pan=-0.2 + 0.2 * i)
    put(bass(hz(-24), 1.4), 2.4, 0.5)
    # ---- explode: converging clicks, rising whoosh, snap at 9.0 s
    put(whoosh(4.2, True, 0.28), 4.8)
    for i in range(26):
        tm = 5.0 + (3.9 * (i / 26) ** 0.8)
        put(marimba(hz(note(int(rng.integers(5, 12)))), 0.25), tm, 0.12, pan=float(rng.uniform(-0.7, 0.7)))
    put(kick(), 9.0, 0.9)
    put(bell(hz(12)), 9.0, 0.35)
    put(bass(hz(-24), 1.0), 9.0, 0.6)
    # ---- hero + gait groove
    for bar_i in range(4, 10):  # 9.6 .. 24.0
        t0 = b(bar_i)
        for q in range(4):
            tm = t0 + q * BEAT
            if bar_i >= 6 or q in (0, 2):
                put(kick(), tm, 0.55 if bar_i < 6 else 0.7)
            put(hat(), tm + BEAT / 2, 0.45 if bar_i >= 5 else 0.25)
            if bar_i >= 6 and q in (1, 3):
                put(clap(), tm, 0.35)
        root = [-24, -24, -19, -22][bar_i % 4]
        for q in (0, 1.5, 2, 3.5):
            put(bass(hz(root), 0.45), t0 + q * BEAT, 0.5)
        if bar_i >= 5:
            for s in range(8):
                deg = [0, 2, 4, 2, 7, 4, 2, 0][(s + bar_i) % 8] + (5 if bar_i % 2 else 0)
                put(marimba(hz(note(deg, 1)), 0.4), t0 + s * BEAT / 2, 0.16, pan=0.35 if s % 2 else -0.35)
    # ---- crab whip, data scan
    put(whoosh(0.9, True, 0.5), 23.8)
    put(whoosh(1.1, True, 0.3), 26.4)
    for i in range(16):
        put(pluck(hz(note([4, 7, 9, 7][i % 4], 1)), 0.18, 0.5), 26.4 + i * BEAT / 2, 0.14)
    # ---- open-source gradient wipe: riser, silent beat 4
    put(riser(1.8), 28.8, 0.6)
    for i in range(6):
        put(clap(0.12), 29.4 + i * 0.3 * (1 - i * 0.03), 0.15 + 0.05 * i)
    for i, deg in enumerate((4, 7, 9)):
        put(pluck(hz(note(deg + 5)), 0.5), 28.8 + 1.8 + i * 0.0 + 0.0, 0.0)
    # beat 4 (30.6-31.2) stays silent
    L[int(30.6 * SR) : int(31.2 * SR)] *= np.linspace(1, 0, int(0.6 * SR)) ** 4
    R[int(30.6 * SR) : int(31.2 * SR)] *= np.linspace(1, 0, int(0.6 * SR)) ** 4
    drop(31.2)
    # ---- RL bed 40.8 .. 45.6
    for bar_i in range(17, 19):
        t0 = b(bar_i)
        for q in range(4):
            put(kick(0.25), t0 + q * BEAT, 0.5)
            put(hat(0.05, 0.4), t0 + q * BEAT + BEAT / 2, 0.35)
        for s in range(16):
            deg = [0, 5, 7, 4, 9, 7, 4, 2][s % 8] + 5
            put(pluck(hz(note(deg, 1)), 0.2, 0.4), t0 + s * BEAT / 4, 0.1, pan=0.5 if s % 2 else -0.5)
        put(bass(hz(-24 if bar_i == 17 else -29), 1.2), t0, 0.5)
    # ---- wink and the end card
    put(bell(hz(12), 1.6), 46.55, 0.25)
    for i, semi in enumerate((0, 4, 7, 12)):
        put(bell(hz(semi + 12), 3.4), 48.0 + i * 0.04, 0.34, pan=-0.3 + 0.2 * i)
    put(bass(hz(-24), 2.4), 48.0, 0.6)

    # ---- master: soft clip, fade out, write
    m = np.stack([L, R], 1)
    m = np.tanh(m * 0.9) * 0.9
    n = int(LEN * SR)
    m = m[:n]
    fade = int(0.9 * SR)
    m[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
    peak = float(np.abs(m).max())
    m = m / max(peak, 1e-6) * 0.89
    with wave.open(str(OUT), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((m * 32767).astype("<i2").tobytes())
    print("wrote", OUT, f"{LEN:.1f}s peak {peak:.2f}")


if __name__ == "__main__":
    full()
