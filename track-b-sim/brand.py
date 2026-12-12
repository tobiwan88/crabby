"""TRMK brand helpers for the demo video: palette, fonts, tracked text, gradient, wordmark.

Colours and type follow trmk-brand-kit (Sunlit Canvas, Plum-Charcoal ink, marigold / emerald /
cobalt, marigold-coral-sky gradient; Sora 800 headlines, Inter body, Fira Code labels). The
kit ships no font files, so they are fetched into track-a-cad/out/brand/fonts by fetch_brand().
"""

import re
import subprocess
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BRAND = Path(__file__).resolve().parents[1] / "track-a-cad/out/brand"
CANVAS, INK, MARIGOLD, EMERALD, COBALT, CORAL, SKY, MUTED = (
    "#F7F6F2", "#22182C", "#FFB703", "#00A859", "#0077E6", "#FF5D8F", "#00A6FB", "#554A61",
)
RAW = "https://raw.githubusercontent.com/tobiwan88/personandingguide/main/trmk-brand-kit/"
FONTS = {
    "Sora": "https://github.com/google/fonts/raw/main/ofl/sora/Sora%5Bwght%5D.ttf",
    "Inter": "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf",
    "FiraCode": "https://github.com/google/fonts/raw/main/ofl/firacode/FiraCode%5Bwght%5D.ttf",
}


def rgb(h, a=None):
    h = h.lstrip("#")
    c = tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
    return c if a is None else (*c, a)


def fetch_brand():
    (BRAND / "fonts").mkdir(parents=True, exist_ok=True)
    (BRAND / "svg").mkdir(exist_ok=True)
    for name, url in FONTS.items():
        if not (BRAND / "fonts" / f"{name}.ttf").exists():
            subprocess.run(["curl", "-sSfL", "-o", str(BRAND / "fonts" / f"{name}.ttf"), url], check=True)
    for n in ("trmk-wordmark-branching-k",):
        if not (BRAND / "svg" / f"{n}.svg").exists():
            subprocess.run(["curl", "-sSfL", "-o", str(BRAND / "svg" / f"{n}.svg"), f"{RAW}{n}.svg"], check=True)


@cache
def font(family, size, weight):
    f = ImageFont.truetype(str(BRAND / "fonts" / f"{family}.ttf"), int(size))
    axes = f.get_variation_axes()
    f.set_variation_by_axes([14, weight] if len(axes) == 2 else [weight])
    return f


def sora(size, w=800):
    return font("Sora", size, w)


def inter(size, w=500):
    return font("Inter", size, w)


def mono(size, w=500):
    return font("FiraCode", size, w)


def text_width(s, f, tracking=0.0):
    return sum(f.getlength(c) + tracking * f.size for c in s) - tracking * f.size


def draw_text(d, xy, s, f, fill, tracking=0.0, anchor="l"):
    """Draw with letter-spacing (tracking in em). Sora headlines use about -0.03 em."""
    x, y = xy
    w = text_width(s, f, tracking)
    if anchor == "m":
        x -= w / 2
    elif anchor == "r":
        x -= w
    for c in s:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + tracking * f.size
    return w


def gradient(size, stops=(MARIGOLD, CORAL, SKY), angle_deg=120, shift=0.0):
    """Elevation Ribbon gradient (marigold, coral, sky). shift slides it for motion."""
    w, h = size
    a = np.radians(angle_deg)
    ys, xs = np.mgrid[0:h, 0:w]
    u = (xs * np.sin(a) - ys * np.cos(a)) / (abs(w * np.sin(a)) + abs(h * np.cos(a)))
    u = (u - u.min()) / (u.max() - u.min())
    u = np.clip((u + shift) % 1.0 if shift else u, 0, 1)
    cols = np.array([rgb(s) for s in stops], float)
    pos = np.linspace(0, 1, len(stops))
    img = np.stack([np.interp(u, pos, cols[:, i]) for i in range(3)], -1)
    return Image.fromarray(img.astype(np.uint8))


def pill(d, xy, s, fill=INK, ink=CANVAS, f=None, pad=(14, 7)):
    """Fira Code pill tag, e.g. EMBEDDED x AI."""
    f = f or mono(18, 500)
    w = text_width(s, f)
    x, y = xy
    h = f.size + 2 * pad[1]
    d.rounded_rectangle([x, y, x + w + 2 * pad[0], y + h], h // 2, fill=fill)
    d.text((x + pad[0], y + pad[1] - 1), s, font=f, fill=ink)
    return w + 2 * pad[0], h


# ---- wordmark: the kit SVG is plain paths and circles, so draw it directly -------------------
def _path_polys(d, steps=14):
    toks = re.findall(r"[MLHVCZ]|-?\d+\.?\d*", d)
    polys, cur, i, pos = [], [], 0, (0.0, 0.0)
    cmd = None
    while i < len(toks):
        t = toks[i]
        if t in "MLHVCZ":
            cmd = t
            i += 1
            if t == "Z":
                if cur:
                    polys.append(cur)
                cur = []
            continue
        if cmd == "M":
            if cur:
                polys.append(cur)
            pos = (float(toks[i]), float(toks[i + 1]))
            cur = [pos]
            i += 2
            cmd = "L"
        elif cmd == "L":
            pos = (float(toks[i]), float(toks[i + 1]))
            cur.append(pos)
            i += 2
        elif cmd == "H":
            pos = (float(toks[i]), pos[1])
            cur.append(pos)
            i += 1
        elif cmd == "V":
            pos = (pos[0], float(toks[i]))
            cur.append(pos)
            i += 1
        elif cmd == "C":
            p0, p1, p2, p3 = pos, *(((float(toks[i + k]), float(toks[i + k + 1]))) for k in (0, 2, 4))
            for s in range(1, steps + 1):
                u = s / steps
                cur.append(tuple((1 - u) ** 3 * p0[j] + 3 * (1 - u) ** 2 * u * p1[j] + 3 * (1 - u) * u * u * p2[j] + u**3 * p3[j] for j in (0, 1)))
            pos = p3
            i += 6
        else:
            i += 1
    if cur:
        polys.append(cur)
    return polys


@cache
def _wordmark_shapes():
    svg = (BRAND / "svg" / "trmk-wordmark-branching-k.svg").read_text()
    ink = [_path_polys(m) for m in re.findall(r'class="ink" d="([^"]+)"', svg)]
    traces = [(m.group(2), m.group(1)) for m in re.finditer(r'<path class="trace-(\w+)" d="([^"]+)"', svg)]
    return ink, traces


def wordmark(height=120, bg=None, scale=4):
    """TRMK wordmark as an RGBA image (transparent unless bg given)."""
    ink, traces = _wordmark_shapes()
    k = height * scale / 160
    W, H = int(640 * k), int(160 * k)
    im = Image.new("RGBA", (W, H), rgb(bg, 255) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for polys in ink:
        # outer contour first, then holes cut out with the background / transparent
        for n, poly in enumerate(polys):
            pts = [(x * k, y * k) for x, y in poly]
            d.polygon(pts, fill=rgb(INK, 255) if n == 0 else ((*rgb(bg), 255) if bg else (0, 0, 0, 0)))
    colors = {"warm": MARIGOLD, "bio": EMERALD, "cool": COBALT}
    for dpath, c in traces:
        toks = re.findall(r"[MLHV]|-?\d+\.?\d*", dpath)
        pts, pos, i, cmd = [], (0, 0), 0, None
        while i < len(toks):
            if toks[i] in "MLHV":
                cmd = toks[i]
                i += 1
                continue
            if cmd in "ML":
                pos = (float(toks[i]), float(toks[i + 1]))
                i += 2
            elif cmd == "H":
                pos = (float(toks[i]), pos[1])
                i += 1
            else:
                pos = (pos[0], float(toks[i]))
                i += 1
            pts.append((pos[0] * k, pos[1] * k))
        d.line(pts, fill=rgb(colors[c], 255), width=int(5 * k), joint="curve")
        for p in (pts[0], pts[-1]):
            r = 2.5 * k
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=rgb(colors[c], 255))
    for cx, cy, c in ((592, 30, MARIGOLD), (592, 80, EMERALD), (592, 130, COBALT)):
        r = 10 * k
        d.ellipse([cx * k - r, cy * k - r, cx * k + r, cy * k + r], fill=rgb(c, 255))
        r = 4 * k
        d.ellipse([cx * k - r, cy * k - r, cx * k + r, cy * k + r], fill=rgb(CANVAS, 255))
    return im.resize((int(640 * height / 160), height), Image.LANCZOS)
