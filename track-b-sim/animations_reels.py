"""Instagram Reels (1080x1920, 25 fps) from the C.R.A.B.B.Y. shots.

    .venv/bin/python track-b-sim/animations_reels.py dance [--workers 6]

Needs the vertical Blender frames (animations_blender.py --vertical, shots heart, dance, winkclose)
in track-a-cad/out/frames/<shot>_v/. Output: track-a-cad/out/reels/crabby_01_dance.mp4 and the
post caption next to it. Every reel carries the persistent honesty pill.
"""

import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animations_audio as A  # noqa: E402
import animations_demo as D  # noqa: E402
import brand as B  # noqa: E402

W, H, FPS = 1080, 1920, 25
D.W, D.H = W, H
D.YY, D.XX = np.mgrid[0:H, 0:W].astype(np.float32)
OUT = D.OUT
FR = OUT / "frames"
PILL = "SIM + REAL CAD · WORK IN PROGRESS"
SAFE_BOTTOM = 1500  # Instagram covers about the bottom 420 px


def block(im, cx, y, s, size, a=1.0, dy=0, fill=B.MARIGOLD, ink=B.INK, tr=-0.03):
    """Sora 800 caption on a flat colour block, centred on cx."""
    f = B.sora(size, 800)
    w = B.text_width(s, f, tr)
    pad = size * 0.28
    box = (cx - w / 2 - pad, y + dy, cx + w / 2 + pad, y + dy + size * 1.2 + pad)
    D.RR(im, box, size * 0.18, B.rgb(fill), a)
    D.T(im, (cx - w / 2, y + dy + pad * 0.55), s, f, B.rgb(ink), tr=tr, a=a)


def chrome(im, a=1.0, marker="CRABBY 01/4", dark=False):
    D.pill(im, (48, 250), PILL, fill=B.CANVAS if dark else B.INK, ink=B.INK if dark else B.CANVAS, size=19, a=a)
    D.T(im, (960, 256), marker, B.mono(22, 600), B.rgb(B.CANVAS if dark else B.INK), tr=0.08, anchor="r", a=a)


# ---------------------------------------------------------------- backdrops ---
def bg_bookend(k, t):
    img = D.rays(540, 930, 24, t * 0.2, [D.CANV, D.tint(D.COR, 0.34)])
    ring = D.rings(np.hypot(D.XX - 540, D.YY - 930), [430, 446, 474, 490], [D.CANV, D.tint(D.MAR, 0.95), D.CANV, D.tint(D.COR, 0.9), D.CANV])
    r = np.hypot(D.XX - 540, D.YY - 930)
    img = np.where((r < 490)[..., None], np.where((r < 430)[..., None], img, ring), img)
    return D.halftone(img, D.COR, 0.5, 30, 8, np.clip((np.abs(D.YY - 930) - 600) / 500, 0, 1))


def bg_dance_v(k, t):
    beat = t / 0.6
    cx, cy = 540, 960
    img = np.broadcast_to(D.PLUM, (H, W, 3)).copy()
    ang = np.arctan2(D.YY - cy, D.XX - cx)
    hue = (ang / (2 * math.pi) + 0.5 + 0.1 * beat) % 1.0
    ramp = np.where(hue[..., None] < 0.5, D.mixc(D.MAR, D.COR, (hue * 2)[..., None]), D.mixc(D.COR, D.SKY, ((hue - 0.5) * 2)[..., None]))
    r = np.hypot(D.XX - cx, D.YY - cy)
    stripe = D.periodic((ang + t * 0.35) / (2 * math.pi) * 20, [0.0, 1.0], r * (2 * math.pi / 20))[..., 0]
    img = img + (ramp - img) * (stripe * 0.36 * np.clip(r / 380, 0.25, 1.0))[..., None]
    for lag, a in ((0, 1.0), (1, 0.55)):
        ph = (beat - lag) % 4
        ring = np.clip(1 - np.abs(r - (220 + ph * 190)) / 7.0, 0, 1) * 0.55 * a * (1 - ph / 4)
        img = img + (D.CANV - img) * ring[..., None]
    return D.halftone(img, D.CANV, 0.13, 26, 6.5, np.clip((r - 300) / 900, 0, 1))


# ---------------------------------------------------------------- the dance reel ---
HEART, DANCE, WINK = 30, 240, 30
TOTAL = HEART + DANCE + WINK  # 300 frames = 12 s = 20 beats at 100 BPM
FIGURES = [(1, "HELLO"), (5, "SHIMMY"), (9, "CLACK"), (13, "RIPPLE")]


def frame_dance(f):
    if f < HEART:
        part, k, tag, j = "heart", f, "heart_v", f + 1
    elif f < HEART + DANCE:
        part, k, tag, j = "dance", f - HEART, "dance_v", f - HEART + 1
    else:
        part, k, tag, j = "wink", f - HEART - DANCE, "winkclose_v", f - HEART - DANCE + 1
    t = f / FPS
    bg = bg_dance_v(k, t) if part == "dance" else bg_bookend(k, t)
    im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert("RGBA")
    if part == "dance":
        sh = D.shadow_layer(tag, j)
        if sh is not None:
            blend = Image.new("RGBA", (W, H), (*[int(c) for c in D.PLUM], 0))
            blend.putalpha(sh.point(lambda v: int(v * 0.55)))
            im.alpha_composite(blend)
    im.alpha_composite(Image.open(FR / tag / f"f_{j:04d}.png").convert("RGBA"))
    im = im.convert("RGB")
    dark = part == "dance"
    chrome(im, marker="CRABBY 01/4", dark=dark)
    if part == "heart":
        a1, d1 = D.word_anim(k, 0, 6)
        a2, d2 = D.word_anim(k, 8, 6)
        block(im, 540, 400, "I was designed", 92, a1, d1)
        block(im, 540, 400 + 150, "with AI.", 92, a2, d2)
    elif part == "dance":
        beat = k / 15 + 1
        start, name = [(b, n) for b, n in FIGURES if beat >= b][-1]
        kk = (beat - start) * 15
        a, dy = D.word_anim(kk, 0, 6)
        pop = 1 + 0.0
        block(im, 540, 1325, name, 104, a, dy)
        n = int(beat) - (start - 1)
        for i in range(4):
            on = i < n
            D.RR(im, (540 - 4 * 30 + i * 60 + 6, 1488, 540 - 4 * 30 + i * 60 + 54, 1500), 6, B.rgb(B.MARIGOLD if on else B.MUTED), 1.0 if on else 0.55)
        D.pill(im, (540 - 150, 330), "DESIGNED WITH AI", fill=B.INK, ink=B.CANVAS, size=24)
    else:
        a, dy = D.word_anim(k, 6, 6)
        block(im, 540, 440, "name its next move", 72, a, dy)
        D.pill(im, (540 - 150, 330), "DESIGNED WITH AI", fill=B.INK, ink=B.CANVAS, size=24, a=D.clamp(k / 6))
    return im


def work(args):
    f, outdir = args
    frame_dance(f).save(outdir / f"r_{f:04d}.png", compress_level=1)
    return f


# ---------------------------------------------------------------- audio ---
def chirp(f0, f1, d=0.14, vib=22.0):
    t = A.tt(d)
    f = f0 + (f1 - f0) * (t / d) ** 0.8
    ph = 2 * np.pi * np.cumsum(f * (1 + 0.03 * np.sin(2 * np.pi * vib * t))) / A.SR
    env = np.minimum(t * 200, 1) * np.exp(-t * 7)
    return ((np.sin(ph) + 0.25 * np.sin(2 * ph)) * env * 0.8).astype(np.float32)


def audio_dance(path):
    A.L[:] = 0
    A.R[:] = 0
    hz, note = A.hz, A.note
    # hook: the crab says it
    for t0, f0, f1 in ((0.0, 520, 780), (0.22, 660, 980), (0.5, 780, 1180)):
        A.put(chirp(f0, f1), t0, 0.5)
    A.put(A.pluck(hz(note(7)), 0.9), 0.0, 0.45)
    A.put(A.bass(hz(-24), 1.2), 0.0, 0.5)
    A.put(A.whoosh(0.5, True, 0.35), 0.7)
    A.drop(1.2)
    # little voice on the figures: "hel-lo", a clack, a wiggle
    for t0, f0, f1 in ((1.2, 600, 840), (1.5, 840, 620)):
        A.put(chirp(f0, f1, 0.16), t0, 0.35)
    A.put(chirp(900, 1300, 0.12), 1.2 + 8 * 0.6, 0.3)
    A.put(chirp(700, 400, 0.18), 1.2 + 12 * 0.6, 0.3)
    # wink and the loop point
    A.put(A.bell(hz(12), 1.4), 10.8, 0.3)
    A.put(chirp(500, 1250, 0.3, 14), 10.9, 0.45)
    A.put(A.marimba(hz(note(9, 1)), 0.4), 11.7, 0.3)
    n = int(12 * A.SR)
    m = np.stack([A.L[:n], A.R[:n]], 1)
    m = np.tanh(m * 0.9) * 0.9
    fin, fout = int(0.01 * A.SR), int(0.12 * A.SR)
    m[:fin] *= np.linspace(0, 1, fin)[:, None]
    m[-fout:] *= np.linspace(1, 0, fout)[:, None]
    m = m / max(float(np.abs(m).max()), 1e-6) * 0.89
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(A.SR)
        w.writeframes((m * 32767).astype("<i2").tobytes())


CAPTION = """I was designed with AI. Name its next move below.

SIM + REAL CAD · work in progress. This crab is not built yet. Every move here is a kinematic simulation on the real CAD.

Co-designed with Antigravity (Gemini Neon), Claude Opus & Sonnet and Astra 6.3.
Open source. Link in bio.

CRABBY 01/4

#robotics #opensource #hexapod #cuterobot #embedded #madewithAI
"""


def main():
    argv = sys.argv[1:]
    name = argv[0] if argv else "dance"
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 6
    assert name == "dance", "only the dance reel exists so far"
    B.fetch_brand()
    out = OUT / "reels"
    frames = out / "dance_frames"
    frames.mkdir(parents=True, exist_ok=True)
    with Pool(workers) as p:
        for i, _ in enumerate(p.imap_unordered(work, [(f, frames) for f in range(TOTAL)], chunksize=4)):
            pass
    wav = out / "dance.wav"
    audio_dance(wav)
    mp4 = out / "crabby_01_dance.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "r_%04d.png"), "-i", str(wav), "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)], check=True)
    (out / "crabby_01_dance_caption.txt").write_text(CAPTION)
    print("wrote", mp4)


if __name__ == "__main__":
    main()
