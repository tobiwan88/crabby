"""Compose the C.R.A.B.B.Y. demo video: real CAD renders from Blender over retro pop-art
backdrops, TRMK typography and live telemetry from the solved animation data.

    .venv/bin/python track-b-sim/animations_demo.py [--only 120-135] [--audio] [--workers 6]

Needs the Blender shot frames (animations_blender.py, one run per shot) in
track-a-cad/out/frames/<shot>/ and the data written by animations.py. Output:
track-a-cad/out/Crabby-Demo.mp4 (1920x1080, 25 fps, 100 BPM bar grid, 50.4 s).
"""

import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand as B  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "track-a-cad/out"
FR = OUT / "frames"
W, H, FPS = 1920, 1080, 25
BEAT = 15  # frames per beat at 100 BPM
BAR = 60
TOTAL = 21 * BAR

# (name, first frame, frames, blender shot, offset into that shot)
SHOTS = [
    ("face", 0, 60, "face", 0),
    ("built", 60, 60, None, 0),
    ("explode", 120, 120, "explode", 0),
    ("hero", 240, 120, "hero", 0),
    ("wave", 360, 120, "wave", 0),
    ("tripod", 480, 120, "tripod", 0),
    ("crab", 600, 60, "crab", 0),
    ("data", 660, 60, "crab", 60),
    ("open", 720, 60, None, 0),
    ("dance", 780, 240, "dance", 0),
    ("rl", 1020, 120, "rl", 0),
    ("wink", 1140, 60, "wink", 0),
    ("end", 1200, 60, None, 0),
]
CAPTION = "KINEMATIC SIMULATION · REAL CAD · HARDWARE BUILD ON HOLD"
CAPTION_FROM, CAPTION_TO = 360, 1140

ANIM = json.loads((OUT / "animations.json").read_text())["clips"]
MOTION = None  # loaded lazily in workers

# ---------------------------------------------------------------- colours ---
C = lambda h: np.array(B.rgb(h), np.float32)
CANV, PLUM, MAR, COR, SKY, EME, COB, MUT = (C(h) for h in (B.CANVAS, B.INK, B.MARIGOLD, B.CORAL, B.SKY, B.EMERALD, B.COBALT, B.MUTED))
mixc = lambda a, b, t: a + (b - a) * t
tint = lambda c, t, base=CANV: mixc(base, c, t)
clamp = lambda x, lo=0.0, hi=1.0: min(max(x, lo), hi)
eout = lambda u: 1 - (1 - clamp(u)) ** 3
esm = lambda u: (lambda y: y * y * (3 - 2 * y))(clamp(u))
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


# ---------------------------------------------------------------- pop-art backdrops ---
def periodic(u, pal, ppu):
    """Hard-edged repeating bands, u in band units, ppu = pixels per band unit (for anti-aliasing)."""
    pal = np.array(pal, np.float32)
    if pal.ndim == 1:
        pal = pal[:, None]
    n = len(pal)
    i = np.floor(u).astype(np.int32)
    fr = u - i
    d = np.minimum(fr, 1 - fr) * ppu
    j = np.where(fr < 0.5, i - 1, i + 1)
    w = 0.5 * np.clip(1 - d / 1.3, 0, 1)
    return pal[i % n] * (1 - w)[..., None] + pal[j % n] * w[..., None]


def rings(r, radii, cols):
    """Concentric flat bands: cols[i] between radii[i-1] and radii[i]."""
    radii = np.array(radii, np.float32)
    cols = np.array(cols, np.float32)
    n = len(radii)
    i = np.searchsorted(radii, r)
    d_out = np.where(i < n, radii[np.minimum(i, n - 1)] - r, 1e3)
    d_in = np.where(i > 0, r - radii[np.maximum(i - 1, 0)], 1e3)
    wo = 0.5 * np.clip(1 - d_out / 1.3, 0, 1)
    wi = 0.5 * np.clip(1 - d_in / 1.3, 0, 1)
    return cols[i] * (1 - wo - wi)[..., None] + cols[np.minimum(i + 1, n)] * wo[..., None] + cols[np.maximum(i - 1, 0)] * wi[..., None]


def rays(cx, cy, n, rot, pal):
    dx, dy = XX - cx, YY - cy
    r = np.hypot(dx, dy)
    u = (np.arctan2(dy, dx) + rot) / (2 * math.pi) * n
    return periodic(u, pal, r * (2 * math.pi / n))


def halftone(img, color, alpha, pitch, rmax, field, ang=45.0):
    a = math.radians(ang)
    gx = (XX * math.cos(a) + YY * math.sin(a)) / pitch
    gy = (-XX * math.sin(a) + YY * math.cos(a)) / pitch
    dist = np.hypot(gx - np.round(gx), gy - np.round(gy)) * pitch
    cov = np.clip((rmax * field - dist) / 1.3 + 0.5, 0, 1) * alpha
    img += (color - img) * cov[..., None]
    return img


def wavy(t, pal, width, amp, lam, speed):
    u = (YY + amp * np.sin(XX / lam + speed * t)) / width
    return periodic(u, pal, width)


def bg_face(k, t):
    img = rays(960, 540, 32, t * 0.10, [CANV, tint(MAR, 0.28)])
    return halftone(img, COR, 0.55, 30, 9, np.clip((np.hypot(XX - 960, YY - 540) - 520) / 700, 0, 1))


def bg_explode(k, t):
    r = np.hypot(XX - 960, (YY - 560) * 1.15)
    img = periodic((r - t * 70) / 96.0, [CANV, tint(SKY, 0.2)], 96)
    return halftone(img, MAR, 0.65, 28, 8, np.clip((YY - 480) / 600, 0, 1) * np.clip((700 - XX) / 700, 0, 1))


def bg_hero(k, t):
    r = np.hypot(XX - 960, YY - 960)
    R0 = 400
    pal = [tint(MAR, 0.95), CANV, tint(COR, 0.95), CANV, tint(SKY, 0.95), CANV]
    band = periodic((r - R0 - 30 * t) / 52.0, pal, 52)
    disk = np.broadcast_to(tint(SKY, 0.5), band.shape)
    w = np.clip((R0 - r) / 1.3 + 0.5, 0, 1)[..., None]
    img = band * (1 - w) + disk * w
    return halftone(img, PLUM, 0.12, 24, 7, np.clip((330 - YY) / 330, 0, 1) * 1.0)


def bg_wave(k, t):
    img = wavy(t, [CANV, tint(SKY, 0.45), CANV, tint(SKY, 0.22)], 74, 46, 210, 1.4)
    sun = np.hypot(XX - 1570, YY - 260)
    sunc = rings(sun, [90, 112, 150, 172, 210, 232], [tint(MAR, 1), CANV, tint(MAR, 0.7), CANV, tint(COR, 0.8), CANV, CANV])
    m = (sun < 232)[..., None]
    return np.where(m, sunc, img)


def bg_tripod(k, t):
    img = rays(960, 700, 36, -t * 0.12, [CANV, tint(SKY, 0.32)])
    return halftone(img, COR, 0.5, 28, 8, np.clip((np.abs(XX - 960) - 700) / 400, 0, 1) + np.clip((YY - 800) / 280, 0, 1) * 0.6)


def bg_crab(k, t):
    img = periodic((YY + 0.18 * XX + t * 260) / 62.0, [CANV, tint(COR, 0.38), CANV, tint(MAR, 0.5)], 62)
    return halftone(img, SKY, 0.4, 26, 8, np.clip((XX - 960) / 960, 0, 1))


def bg_dance(k, t):
    beat = t / 0.6
    img = np.broadcast_to(PLUM, (H, W, 3)).copy()
    ang = np.arctan2(YY - 560, XX - 960)
    hue = (ang / (2 * math.pi) + 0.5 + 0.1 * beat) % 1.0
    ramp = np.where(hue[..., None] < 0.5, mixc(MAR, COR, (hue * 2)[..., None]), mixc(COR, SKY, ((hue - 0.5) * 2)[..., None]))
    r = np.hypot(XX - 960, YY - 560)
    u = (ang + t * 0.35) / (2 * math.pi) * 24
    stripe = periodic(u, [0.0, 1.0], r * (2 * math.pi / 24))[..., 0]
    strength = 0.34 * np.clip(r / 420, 0.2, 1.0)
    img = img + (ramp - img) * (stripe * strength)[..., None]
    pulse = (beat % 1.0)
    for lag, a in ((0, 1.0), (1, 0.55)):
        rr = 260 + ((beat - lag) % 4) * 190 + pulse * 0
        ring = np.clip(1 - np.abs(r - rr) / 7.0, 0, 1) * 0.55 * a * (1 - ((beat - lag) % 4) / 4)
        img = img + (CANV - img) * ring[..., None]
    return halftone(img, CANV, 0.13, 26, 6.5, np.clip((np.hypot(XX - 960, YY - 560) - 300) / 900, 0, 1))


def bg_rl(k, t):
    img = wavy(t, [CANV, tint(SKY, 0.18), CANV, tint(MAR, 0.22)], 90, 24, 300, 0.9)
    return halftone(img, PLUM, 0.07, 20, 5, np.ones_like(XX))


def bg_wink(k, t):
    img = rays(960, 520, 28, t * 0.16, [CANV, tint(COR, 0.34)])
    r = np.hypot(XX - 960, YY - 520)
    ring = rings(r, [330, 346, 372, 388], [CANV, tint(MAR, 0.95), CANV, tint(COR, 0.9), CANV])
    return np.where((r < 388)[..., None], ring * 0.0 + np.where((r < 330)[..., None], img, ring), img)


def bg_gradient(k, t):
    g = np.asarray(B.gradient((W, H), (B.MARIGOLD, B.CORAL, B.SKY), 120, shift=(t * 0.05) % 1.0), np.float32)
    r = np.hypot(XX - 1500, YY - 1100)
    ring = np.clip(1 - np.abs(((r - t * 60) % 120) - 60) / 2.0, 0, 1) * 0.0
    arcs = periodic((r - t * 50) / 40.0, [0.0, 1.0], 40)[..., 0] * (r > 260) * (r < 900)
    g = g + (C(B.CANVAS) - g) * (arcs * 0.22)[..., None]
    return halftone(g, PLUM, 0.16, 24, 6.5, np.clip((XX - 200) / 1400, 0, 1) * np.clip((420 - YY) / 420, 0, 1) + 0.0)


def bg_plum(k, t):
    img = np.broadcast_to(PLUM, (H, W, 3)).copy()
    return halftone(img, tint(MUT, 0.8, PLUM), 0.9, 30, 4.5, np.clip(1 - np.hypot(XX - 960, YY - 540) / 900, 0.15, 1))


def bg_end(k, t):
    img = np.broadcast_to(CANV, (H, W, 3)).copy()
    band = periodic((YY - 930 + 0.0 * XX) / 22.0, [MAR, COR, SKY, CANV], 22)
    m = (YY > 930)[..., None]
    img = np.where(m, band, img)
    return halftone(img, COR, 0.35, 28, 7, np.clip((np.hypot(XX - 960, YY - 450) - 650) / 500, 0, 1) * (YY < 930))


BG = dict(face=bg_face, explode=bg_explode, hero=bg_hero, wave=bg_wave, tripod=bg_tripod, crab=bg_crab, data=bg_crab,
          dance=bg_dance, rl=bg_rl, wink=bg_wink, open=bg_gradient, built=bg_plum, end=bg_end)


# ---------------------------------------------------------------- drawing helpers ---
def paste_mask(im, color, mask, a=1.0, at=(0, 0)):
    if a < 1:
        mask = mask.point(lambda v: int(v * a))
    im.paste(tuple(int(c) for c in color), at, mask)


def T(im, xy, s, f, color, tr=0.0, anchor="l", a=1.0, dy=0):
    if a <= 0.01 or not s:
        return 0
    w = B.text_width(s, f, tr)
    x = xy[0] - (w / 2 if anchor == "m" else w if anchor == "r" else 0)
    y = xy[1] + dy
    pad = 6
    box = (int(x) - pad, int(y) - pad, int(x + w) + pad + 2, int(y + f.size * 1.5) + pad)
    m = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
    B.draw_text(ImageDraw.Draw(m), (x - box[0], y - box[1]), s, f, 255, tr, "l")
    paste_mask(im, color, m, a, (box[0], box[1]))
    return w


def RR(im, box, r, color, a=1.0, outline=None, ow=2, dash=None):
    x0, y0, x1, y1 = (int(v) for v in box)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    m = Image.new("L", (x1 - x0 + 2, y1 - y0 + 2), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, x1 - x0, y1 - y0], r, fill=255)
    if color is not None:
        paste_mask(im, color, m, a, (x0, y0))
    if outline is not None:
        m2 = Image.new("L", m.size, 0)
        d2 = ImageDraw.Draw(m2)
        d2.rounded_rectangle([0, 0, x1 - x0, y1 - y0], r, outline=255, width=ow)
        if dash:
            # dashed look: a diagonal stripe mask that slides with time
            sx = Image.new("L", m.size, 0)
            dsx = ImageDraw.Draw(sx)
            for gx in range(-dash[2] % (dash[0] + dash[1]) - (dash[0] + dash[1]), m.size[0] + m.size[1], dash[0] + dash[1]):
                dsx.polygon([(gx, 0), (gx + dash[0], 0), (gx + dash[0] - m.size[1], m.size[1]), (gx - m.size[1], m.size[1])], fill=255)
            m2 = Image.fromarray(np.minimum(np.asarray(m2), np.asarray(sx)))
        paste_mask(im, outline if not isinstance(outline, str) else B.rgb(outline), m2, a, (x0, y0))


def pill(im, xy, s, fill=B.INK, ink=B.CANVAS, size=21, a=1.0, typed=None):
    f = B.mono(size, 600)
    if typed is not None:
        n = int(typed * 2)
        s_vis = s[:n] + ("▌" if n < len(s) and int(typed * 0.6) % 2 == 0 else "")
    else:
        s_vis = s
    w = B.text_width(s, f)
    px, py = 18, 10
    h = size + 2 * py
    RR(im, (xy[0], xy[1], xy[0] + w + 2 * px, xy[1] + h), h // 2, B.rgb(fill), a)
    T(im, (xy[0] + px, xy[1] + py - 1), s_vis, f, B.rgb(ink), a=a)
    return w + 2 * px, h


def AA(im, box, color, fn, a=1.0):
    """Anti-aliased vector painter: fn(draw, scale) draws in box-local 2x coordinates."""
    x0, y0, x1, y1 = (int(v) for v in box)
    w, h = x1 - x0, y1 - y0
    m = Image.new("L", (w * 2, h * 2), 0)
    fn(ImageDraw.Draw(m), 2)
    m = m.resize((w, h), Image.LANCZOS)
    paste_mask(im, color, m, a, (x0, y0))


def word_anim(k, start, dur=8):
    u = clamp((k - start) / dur)
    e = eout(u)
    return e, 24 * (1 - e)


def blend_over(im, color, a):
    if a > 0:
        im.paste(tuple(int(c) for c in color), (0, 0), Image.new("L", im.size, int(255 * clamp(a))))


# ---------------------------------------------------------------- data ---
class Data:
    def __init__(self):
        self.frames = {n: np.array(c["frames"], np.float32) for n, c in ANIM.items()}
        self.rep = {n: c["report"] for n, c in ANIM.items()}
        hips = [v["hip_kgf_cm"] for n, v in self.rep.items() if n != "dance"]
        self.hip_lo, self.hip_hi = min(hips), max(hips)
        self.contact = None

    def at(self, name, k, speed=2.0):
        a = self.frames[name]
        return a[int(round(k * speed)) % len(a)]

    def window(self, name, k, n=100, step=2):
        a = self.frames[name]
        idx = [(int(round(k * 2)) - j * step) % len(a) for j in range(n)][::-1]
        return a[idx]

    def stance(self):
        if self.contact is None:
            import animations

            clip = animations.locomotion(*animations.CLIPS[1])
            feet = np.array(clip["contacts"])
            z = feet[:, :, 2] - feet[:, :, 2].min(axis=0)
            self.contact = z <= animations.TOUCH + 1e-6  # True = foot on the floor
        return self.contact


DATA = None


# ---------------------------------------------------------------- shot overlays ---
def caption(im, k_global, ink=B.INK):
    if CAPTION_FROM <= k_global < CAPTION_TO:
        a = 0.7 * clamp((k_global - CAPTION_FROM) / 10)
        T(im, (64, 1030), CAPTION, B.mono(17, 500), B.rgb(ink), tr=0.04, a=a)


def panel(im, box, title, a=1.0, dark=False):
    RR(im, box, 22, B.rgb(B.INK) if dark else B.rgb(B.CANVAS), 0.9 * a)
    RR(im, box, 22, None, a, outline=B.rgb(B.CANVAS if dark else B.INK), ow=2)
    T(im, (box[0] + 24, box[1] + 18), title, B.mono(18, 600), B.rgb(B.MARIGOLD if dark else B.MUTED), tr=0.06, a=a)


SERIES_COL = [B.MARIGOLD, B.CORAL, B.SKY, B.EMERALD, B.COBALT, B.MUTED]


def trace_panel(im, box, series, title, a=1.0, dark=False, cols=SERIES_COL, labels=None):
    panel(im, box, title, a, dark)
    x0, y0, x1, y1 = box
    ix0, iy0, ix1, iy1 = x0 + 24, y0 + 56, x1 - 24, y1 - 22
    for n, s in enumerate(series):
        s = np.asarray(s, np.float32)
        lo, hi = float(s.min()), float(s.max())
        span = max(hi - lo, 1e-3)
        pts = [((i / (len(s) - 1)) * (ix1 - ix0), (1 - (v - lo) / span) * (iy1 - iy0 - 6) + 3) for i, v in enumerate(s)]
        AA(im, (ix0, iy0, ix1, iy1), B.rgb(cols[n % len(cols)]), lambda d, sc, pts=pts: d.line([(x * sc, y * sc) for x, y in pts], fill=255, width=3 * sc, joint="curve"), a)
    AA(im, (ix1 - 2, iy0 - 4, ix1 + 2, iy1 + 4), B.rgb(B.CORAL), lambda d, sc: d.rectangle([0, 0, 4 * sc, (iy1 - iy0 + 8) * sc], fill=255), a)


def action_bars(im, box, vals, title, a=1.0, dark=False):
    panel(im, box, title, a, dark)
    x0, y0, x1, y1 = box
    ix0, iy0, ix1, iy1 = x0 + 24, y0 + 60, x1 - 24, y1 - 40
    n = len(vals)
    gap = 4
    bw = (ix1 - ix0 - gap * (n - 1)) / n
    group = [B.MARIGOLD] * 12 + [B.EMERALD] * 4 + [B.SKY] * 6
    for i, v in enumerate(vals):
        h = max(4, (iy1 - iy0) * clamp(v))
        RR(im, (ix0 + i * (bw + gap), iy1 - h, ix0 + i * (bw + gap) + bw, iy1), 3, B.rgb(group[i] if i < 12 or i >= 16 else B.CORAL), a)
    T(im, (ix0, iy1 + 10), "YAW·HIP ×12", B.mono(13, 500), B.rgb(B.MUTED if not dark else B.CANVAS), a=0.8 * a)
    T(im, (ix1, iy1 + 10), "KNEE ×6 · ARMS ×4", B.mono(13, 500), B.rgb(B.MUTED if not dark else B.CANVAS), anchor="r", a=0.8 * a)


def typed_len(k, start, cps=2.0):
    return max(0.0, (k - start) * cps)


def ov_built(im, k, kg):
    words = [("built", 0, B.CANVAS), ("by", 15, B.CANVAS), ("AI,", 30, B.MARIGOLD)]
    f = B.sora(236, 800)
    ws = [B.text_width(w, f, -0.03) for w, _, _ in words]
    space = 0.32 * f.size
    total = sum(ws) + space * 2
    x = 960 - total / 2
    for (w, s, c), wd in zip(words, ws):
        a, dy = word_anim(k, s)
        T(im, (x, 340), w, f, B.rgb(c), tr=-0.03, a=a, dy=dy)
        x += wd + space
    T(im, (64, 64), "01 / BUILD", B.mono(18, 600), B.rgb(B.MARIGOLD), tr=0.08, a=clamp(k / 8))


def ov_explode(im, k, kg):
    pill(im, (64, 64), "EXPLODED VIEW · REAL CAD", a=clamp(k / 6))
    pill(im, (64, 960), "377 CAD PARTS · 22 SERVOS · ESP32-S3", typed=typed_len(k, 22))
    if k >= 105:
        a, dy = word_anim(k, 105, 7)
        T(im, (96, 118), "for AI.", B.sora(200, 800), B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    if 105 <= k < 108:
        blend_over(im, C("#FFFFFF"), (0.85, 0.4, 0.15)[k - 105])


def ov_hero(im, k, kg):
    a, dy = word_anim(k, 6)
    T(im, (96, 44), "C.R.A.B.B.Y.", B.sora(128, 800), B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    a, dy = word_anim(k, 22)
    T(im, (100, 200), "Cute Responsive Articulated Buddy Bot for You", B.inter(34, 600), B.rgb(B.INK), a=a, dy=dy)
    pill(im, (64, 960), "195 × 177 × 99 mm · 305 g", typed=typed_len(k, 40))


def ov_wave(im, k, kg):
    rep = DATA.rep["walk_forward_wave"]
    pill(im, (64, 64), f"WAVE GAIT · {rep['speed_mm_s']:.1f} mm/s", typed=typed_len(k, 4))
    a = clamp((k - 14) / 8)
    w = DATA.window("walk_forward_wave", k, 150, 2)
    knees = [w[:, 16 + i] for i in range(6)]
    trace_panel(im, (1290, 700, 1856, 990), knees, "KNEE ANGLES · 6 JOINTS · LIVE", a)
    T(im, (1290, 1004), "one leg swings at a time", B.mono(15, 500), B.rgb(B.MUTED), a=0.9 * a)
    caption(im, kg)


def ov_tripod(im, k, kg):
    rep = DATA.rep["walk_forward_tripod"]
    pill(im, (64, 64), f"TRIPOD GAIT · {rep['speed_mm_s']:.0f} mm/s", typed=typed_len(k, 4))
    a = clamp((k - 14) / 8)
    box = (1290, 640, 1856, 990)
    panel(im, box, "FOOT CONTACT · 2 s CYCLE", a)
    st = DATA.stance()
    cyc = 100
    names = ["LF", "LM", "LR", "RF", "RM", "RR"]
    x0, x1 = box[0] + 78, box[2] - 28
    for r in range(6):
        y = box[1] + 62 + r * 38
        T(im, (box[0] + 28, y + 2), names[r], B.mono(18, 600), B.rgb(B.INK), a=a)
        RR(im, (x0, y, x1, y + 26), 6, B.rgb(B.INK), 0.07 * a)
        run = None
        for i in range(cyc + 1):
            on = st[i % cyc, r]
            if on and run is None:
                run = i
            if (not on or i == cyc) and run is not None:
                xa, xb = x0 + (x1 - x0) * run / cyc, x0 + (x1 - x0) * i / cyc
                RR(im, (xa + 1, y + 2, xb - 1, y + 24), 5, B.rgb(B.MARIGOLD if r % 2 == 0 else B.CORAL), a)
                run = None
    cur = x0 + (x1 - x0) * ((int(round(k * 2)) % cyc) / cyc)
    RR(im, (cur - 2, box[1] + 54, cur + 2, box[1] + 62 + 6 * 38 - 6), 2, B.rgb(B.INK), a)
    if k >= 40:
        pill(im, (64, 960 - 60), f"HIP LOAD {DATA.hip_lo:.2f}–{DATA.hip_hi:.2f} kgf·cm  ·  STALL 0.8", fill=B.MARIGOLD, ink=B.INK, typed=typed_len(k, 40, 2.5))
    caption(im, kg)


def under_crab(im, k, kg):
    """Poster type behind the robot."""
    f = B.sora(150, 800)
    a, dy = word_anim(k, 14)
    w = T(im, (80, 64), "Sideways.", f, B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    a, dy = word_anim(k, 30)
    T(im, (80 + w + 0.3 * f.size, 64), "Obviously.", f, B.rgb(B.COBALT), tr=-0.03, a=a, dy=dy)


def ov_crab(im, k, kg):
    pill(im, (64, 64 + 0), "CRAB WALK · TRIPOD · 24 mm/s", typed=typed_len(k, 4)) if False else None
    pill(im, (64, 960), "CRAB WALK · TRIPOD · 24 mm/s", typed=typed_len(k, 4))
    caption(im, kg)


def ov_data(im, k, kg):
    scan = int(W * esm(k / 22))
    if scan > 0:
        shade = Image.new("L", (scan, H), int(255 * 0.62))
        im.paste(tuple(int(c) for c in PLUM), (0, 0), shade)
        d = ImageDraw.Draw(im)
        for gx in range(0, scan, 64):
            d.line([(gx, 0), (gx, H)], fill=tuple(int(c) for c in mixc(PLUM, CANV, 0.12)), width=1)
        for gy in range(0, H, 64):
            d.line([(0, gy), (scan, gy)], fill=tuple(int(c) for c in mixc(PLUM, CANV, 0.12)), width=1)
        g = B.gradient((8, H), (B.MARIGOLD, B.CORAL, B.SKY), 90)
        im.paste(g, (max(scan - 4, 0), 0))
    if k >= 20:
        vals = DATA.at("crab_left_tripod", 60 + k)
        lo, hi = DATA.frames["crab_left_tripod"].min(0), DATA.frames["crab_left_tripod"].max(0)
        norm = (vals - lo) / np.maximum(hi - lo, 1e-4)
        action_bars(im, (1290, 690, 1856, 990), norm, "22 CHANNELS · 50 Hz FRAMES", clamp((k - 20) / 8), dark=True)
    pill(im, (64, 64), "CRAB WALK · SOLVED JOINT TARGETS", fill=B.MARIGOLD, ink=B.INK, a=clamp(k / 8))
    if k >= 24:
        pill(im, (64, 880), "22 CH · 50 Hz FRAMES", fill=B.CANVAS, ink=B.INK, typed=typed_len(k, 24))
    if k >= 36:
        w, h = pill(im, (64, 950), "396 POSES · 0 MESH COLLISIONS", fill=B.EMERALD, ink=B.CANVAS, typed=typed_len(k, 36, 2.5))
    caption(im, kg, ink=B.CANVAS)


def ov_open(im, k, kg):
    f = B.sora(160, 800)
    a, dy = word_anim(k, 10)
    T(im, (120, 330), "An open-source,", f, B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    a, dy = word_anim(k, 25)
    T(im, (120, 510), "fun, cute robot", f, B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    pill(im, (124, 740), "OPEN SOURCE · BUILT TO BE HACKED", fill=B.INK, ink=B.CANVAS, a=clamp((k - 34) / 8))


DANCE_FIG = [(1, "HELLO BOB"), (5, "SIDEWAYS SHIMMY"), (9, "CLACK + WIGGLE"), (13, "RIPPLE + BUTTON")]


def ov_dance(im, k, kg):
    beat = k / BEAT + 1
    name = [n for b, n in DANCE_FIG if beat >= b][-1]
    start = [b for b, n in DANCE_FIG if beat >= b][-1]
    kk = (beat - start) * BEAT
    pill(im, (64, 64), name, fill=B.CANVAS, ink=B.INK, typed=kk * 1.2 + 2)
    n = int(beat)
    T(im, (1856, 64), f"BEAT {min(n, 16):02d} / 16", B.mono(22, 600), B.rgb(B.CANVAS), tr=0.08, anchor="r")
    for i in range(16):
        on = i < n
        RR(im, (1856 - 16 * 24 + i * 24, 108, 1856 - 16 * 24 + i * 24 + 18, 120), 4, B.rgb(B.MARIGOLD if on else B.MUTED), 1.0 if on else 0.5)
    caption(im, kg, ink=B.CANVAS)


def ov_rl(im, k, kg):
    t = k
    w = DATA.window("walk_forward_tripod", k, 150, 2)
    pill(im, (64, 64), "RL INTERFACE · SIMULATED", a=clamp(k / 6))
    # left: observations
    obs = [w[:, 1], w[:, 3], w[:, 5], w[:, 7], w[:, 9], w[:, 11]]
    trace_panel(im, (64, 160, 540, 530), obs, "OBSERVATIONS · 6 HIP JOINTS", clamp(k / 10))
    # right: actions, 22 live bars
    vals = DATA.at("walk_forward_tripod", k)
    lo, hi = DATA.frames["walk_forward_tripod"].min(0), DATA.frames["walk_forward_tripod"].max(0)
    norm = (vals - lo) / np.maximum(hi - lo, 1e-4)
    action_bars(im, (1380, 160, 1856, 530), norm, "ACTIONS · 22 CHANNELS · 50 Hz", clamp((k - 6) / 10))
    # centre: the policy box
    pulse = 0.5 + 0.5 * math.sin(k / 4.0)
    bx = (640, 130, 1280, 290)
    a = clamp((k - 14) / 8)
    RR(im, bx, 26, B.rgb(B.MARIGOLD), (0.12 + 0.1 * pulse) * a)
    RR(im, bx, 26, None, a, outline=B.rgb(B.MARIGOLD), ow=4, dash=(26, 14, k * 3))
    T(im, (960, 174), "your policy here", B.mono(40, 600), B.rgb(B.INK), anchor="m", a=a)
    T(im, (960, 232), "obs → action · 50 Hz", B.mono(20, 500), B.rgb(B.MUTED), anchor="m", a=a)
    for (xa, xb, y) in ((540, 640, 210), (1280, 1380, 210)):
        for j in range(5):
            u = ((k * 0.07 + j / 5) % 1.0)
            cx = xa + (xb - xa) * u
            AA(im, (cx - 8, y - 8, cx + 8, y + 8), B.rgb(B.CORAL), lambda d, sc: d.ellipse([2 * sc, 2 * sc, 14 * sc, 14 * sc], fill=255), a * 0.9 * math.sin(math.pi * u))
    a, dy = word_anim(k, 38)
    f = B.sora(92, 800)
    a2, dy2 = word_anim(k, 54)
    wd = B.text_width("to play with ", f, -0.03)
    wd2 = B.text_width("RL.", f, -0.03)
    tot = wd + wd2
    # re-draw as one centred phrase so the words land side by side
    T(im, (960 - tot / 2, 855), "to play with", f, B.rgb(B.INK), tr=-0.03, a=a, dy=dy)
    T(im, (960 - tot / 2 + wd, 855), "RL.", f, B.rgb(B.COBALT), tr=-0.03, a=a2, dy=dy2)
    if k >= 62:
        pill(im, (960 - 380, 975), "JOINT TARGETS · BODY ATTITUDE · RL GYM: NEXT", fill=B.INK, ink=B.CANVAS, typed=typed_len(k, 62, 2.5))
    caption(im, kg)


def ov_wink(im, k, kg):
    f = B.inter(36, 500)
    a = clamp((k - 14) / 10)
    T(im, (960, 902), "CO-DESIGNED WITH", B.mono(18, 600), B.rgb(B.MUTED), tr=0.12, anchor="m", a=a)
    line = "Antigravity (Gemini Neon)  ·  Claude Opus & Sonnet  ·  Astra 6.3"
    T(im, (960, 940), line, f, B.rgb(B.INK), anchor="m", a=a, dy=8 * (1 - eout((k - 14) / 10)))
    caption(im, kg)


WORDMARK = None


def ov_end(im, k, kg):
    global WORDMARK
    if WORDMARK is None:
        WORDMARK = B.wordmark(170)
    wm = WORDMARK
    a = eout(k / 10)
    im.paste(wm.convert("RGB"), (960 - wm.width // 2, 330 + int(14 * (1 - a))), wm.split()[3].point(lambda v: int(v * a)))
    w, h = 300, 54
    if k >= 8:
        pill(im, (960 - 112, 330 + wm.height + 20), "EMBEDDED × AI", a=clamp((k - 8) / 6))
    u = esm((k - 5) / 30)
    if u > 0:
        x0, x1 = 960 - 330, 960 - 330 + 660 * u
        g = B.gradient((660, 10), (B.MARIGOLD, B.CORAL, B.SKY), 0)
        m = Image.new("L", (660, 10), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, 660 * u, 9], 5, fill=255)
        im.paste(g, (int(960 - 330), 330 + wm.height + 118), m)
    a = clamp((k - 20) / 8)
    T(im, (960, 330 + wm.height + 150), "build from AI · for AI · open source", B.inter(30, 500), B.rgb(B.MUTED), anchor="m", a=a)


OVER = dict(built=ov_built, explode=ov_explode, hero=ov_hero, wave=ov_wave, tripod=ov_tripod, crab=ov_crab, data=ov_data,
            open=ov_open, dance=ov_dance, rl=ov_rl, wink=ov_wink, end=ov_end)


# ---------------------------------------------------------------- compositing ---
def shadow_layer(shot, local_f):
    path = FR / f"{shot}_shadow.json"
    if not path.exists():
        return None
    data = SHADOW.get(shot)
    if data is None:
        data = SHADOW[shot] = json.loads(path.read_text())
    rec = data.get(str(local_f))
    if not rec:
        return None
    big = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(big)
    p = rec["body"]
    cx, cy = p[0][0] * W, p[0][1] * H
    rx = max(abs(p[1][0] - p[0][0]), abs(p[2][0] - p[0][0])) * W
    ry = max(abs(p[3][1] - p[0][1]), abs(p[4][1] - p[0][1])) * H
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=120)
    big = big.filter(ImageFilter.GaussianBlur(26))
    small = Image.new("L", (W, H), 0)
    ds = ImageDraw.Draw(small)
    for f in rec["feet"]:
        fx, fy = f[0] * W, f[1] * H
        r = abs(f[2] - f[0]) * W
        ds.ellipse([fx - r, fy - r * 0.45, fx + r, fy + r * 0.45], fill=140)
    small = small.filter(ImageFilter.GaussianBlur(4))
    return Image.fromarray(np.maximum(np.asarray(big), np.asarray(small)))


SHADOW = {}


def shot_of(f):
    for s in SHOTS:
        if s[1] <= f < s[1] + s[2]:
            return s
    raise ValueError(f)


def render_frame(f):
    global DATA, MOTION
    if DATA is None:
        DATA = Data()
        MOTION = json.loads((OUT / "blender_motion.json").read_text())
    name, start, n, shot, off = shot_of(f)
    k = f - start
    t = k / FPS
    bgf = BG[name]
    bg = bgf(k, t)
    im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
    if name == "crab":
        under_crab(im, k, f)
    im = im.convert("RGBA")
    if shot:
        j = off + k + 1
        sh = shadow_layer(shot, j)
        if sh is not None:
            blend = Image.new("RGBA", (W, H), (*[int(c) for c in PLUM], 0))
            blend.putalpha(sh.point(lambda v: int(v * 0.55)))
            im.alpha_composite(blend)
        img = Image.open(FR / shot / f"f_{j:04d}.png").convert("RGBA")
        if name == "crab" and k < 16:  # whip pan blur
            amt = int(54 * (1 - k / 16) ** 2)
            if amt > 1:
                arr = np.asarray(img, np.float32)
                acc = np.zeros_like(arr)
                steps = 9
                for s in range(steps):
                    acc += np.roll(arr, int((s - steps // 2) * amt / steps), axis=1)
                img = Image.fromarray((acc / steps).astype(np.uint8))
        im.alpha_composite(img)
    im = im.convert("RGB")
    if name in OVER:
        OVER[name](im, k, f)
    if name == "face" and k < 6:
        blend_over(im, CANV, 1 - k / 6)
    return im


def work(args):
    f, outdir = args
    render_frame(f).save(outdir / f"d_{f:04d}.png", compress_level=1)
    return f


def main():
    argv = sys.argv[1:]
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 6
    rng = range(TOTAL)
    if "--only" in argv:
        a, b = argv[argv.index("--only") + 1].split("-")
        rng = range(int(a), int(b) + 1)
    outdir = OUT / "demo_frames"
    outdir.mkdir(exist_ok=True)
    B.fetch_brand()
    with Pool(workers) as p:
        for i, _ in enumerate(p.imap_unordered(work, [(f, outdir) for f in rng], chunksize=4)):
            if i % 100 == 0:
                print("frames", i, flush=True)
    if "--only" in argv:
        return
    mp4 = OUT / "Crabby-Demo-silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(outdir / "d_%04d.png"), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)


if __name__ == "__main__":
    main()
