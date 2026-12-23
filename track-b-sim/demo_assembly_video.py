"""Short LinkedIn demo: exploded assembly of C.R.A.B.B.Y., TRMK branding, mini explanation.

    blender -b -P track-b-sim/x_exploded.py -- --blender --samples 24 --frames 150   # frames
    .venv/bin/python track-b-sim/demo_assembly_video.py                              # composite + mp4

Output: track-a-cad/out/Crabby-Assembly-LinkedIn.mp4 (1280x720, 24 fps, silent).
"""

import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from brand import CANVAS, CORAL, INK, MARIGOLD, MUTED, SKY, draw_text, fetch_brand, gradient, inter, mono, pill, rgb, sora, wordmark

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "track-a-cad/out"
FRAMES = sorted((OUT / "demo-frames").glob("f_*.png"))
W, H, FPS = 1280, 720, 24

INTRO, PCB, OUTRO = 84, 84, 60  # still frames: acronym intro, PCB scene, end card
ACRO = (('C', 'Cute'), ('R', 'Responsive'), ('A', 'Articulated'), ('B', 'Buddy'), ('B', 'Bot'), ('Y', 'for You'))


def backdrop():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.broadcast_to(np.array(rgb(CANVAS), np.float32), (H, W, 3)).copy()
    for cx, cy, rx, ry, col, st in (
        (W * 0.12, H * 0.9, 520, 340, MARIGOLD, 0.16),
        (W * 0.9, H * 0.1, 560, 360, SKY, 0.15),
        (W * 0.8, H * 0.85, 460, 300, CORAL, 0.09),
    ):
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        w = (np.clip(1 - d, 0, 1) ** 1.8 * st)[..., None]
        img = img * (1 - w) + np.array(rgb(col), np.float32) * w
    gx, gy = xx % 32, yy % 32
    dot = np.clip(1.4 - np.hypot(np.minimum(gx, 32 - gx), np.minimum(gy, 32 - gy)), 0, 1)[..., None]
    img = img * (1 - 0.05 * dot) + np.array(rgb(INK), np.float32) * 0.05 * dot
    return Image.fromarray(img.astype(np.uint8)).convert("RGBA")


def fade(i, a, b, ramp=8):
    """1 inside [a, b), linear ramps at both ends."""
    if i < a or i >= b:
        return 0.0
    return min(1.0, (i - a + 1) / ramp, (b - i) / ramp)


def caption(im, head, sub, alpha, y=580):
    """Plain text on the canvas (no panel); a soft canvas halo keeps it legible over the robot."""
    if alpha <= 0:
        return
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    halo = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for lay, col, dy in ((halo, (*rgb(CANVAS), int(255 * alpha)), 0), (layer, None, 0)):
        d = ImageDraw.Draw(lay)
        c1 = col or (*rgb(INK), int(255 * alpha))
        c2 = col or (*rgb(MUTED), int(255 * alpha))
        draw_text(d, (W // 2, y), head, sora(44, 800), c1, tracking=-0.03, anchor="m")
        draw_text(d, (W // 2, y + 66), sub, inter(25, 500), c2, anchor="m")
    halo = halo.filter(ImageFilter.GaussianBlur(7))
    halo.putalpha(halo.getchannel('A').point(lambda v: int(v * 0.8)))
    im.alpha_composite(halo)
    im.alpha_composite(layer)


def acronym(im, k):
    """C.R.A.B.B.Y. spelled out, one word after another."""
    d = ImageDraw.Draw(im)
    col = W // 6
    for n, (ch, word) in enumerate(ACRO):
        a = fade(k, 6 + n * 8, INTRO + 1, 8)
        a = 1.0 if a > 0 and k >= 6 + n * 8 + 8 else a
        if k < 6 + n * 8:
            continue
        if k >= INTRO - 8:
            a = min(a, (INTRO - k) / 8)
        cx = col * n + col // 2
        draw_text(d, (cx, 560), ch, sora(84, 800), (*rgb((CORAL, MARIGOLD, SKY)[n % 3]), int(255 * a)), tracking=-0.03, anchor="m")
        draw_text(d, (cx, 662), word, inter(26, 600), (*rgb(INK), int(255 * a)), anchor="m")


def shadowed(im, pic, xy, alpha=1.0):
    pad = 40
    sh = Image.new("RGBA", (pic.width + 2 * pad, pic.height + 2 * pad), (0, 0, 0, 0))
    m = Image.new("L", sh.size, 0)
    m.paste(pic.getchannel("A").point(lambda v: int(v * 0.28 * alpha)), (pad, pad))
    sh.putalpha(m.filter(ImageFilter.GaussianBlur(14)))
    if alpha < 1:
        pic = pic.copy()
        pic.putalpha(pic.getchannel("A").point(lambda v: int(v * alpha)))
    im.alpha_composite(sh, (xy[0] - pad + 6, xy[1] - pad + 14))
    im.alpha_composite(pic, xy)


def solid(path):
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v > 235 else 0)  # drop KiCad's baked-in floor shadow
    im.putalpha(a)
    return im.crop(a.getbbox())


def pcb_scene(im, e, pics):
    a = min(1.0, (e + 1) / 10) * min(1.0, (PCB - e) / 10)
    d = ImageDraw.Draw(im)
    for (pic, label, sub, cx, wd) in pics:
        h = int(pic.height * wd / pic.width)
        p = pic.resize((wd, h), Image.LANCZOS)
        slide = int((1 - min(1.0, (e + 1) / 14)) * 30)
        shadowed(im, p, (cx - wd // 2, 330 - h // 2 + slide), a)
        draw_text(d, (cx, 520), label, sora(34, 800), (*rgb(INK), int(255 * a)), tracking=-0.03, anchor="m")
        draw_text(d, (cx, 570), sub, inter(22, 500), (*rgb(MUTED), int(255 * a)), anchor="m")
    draw_text(d, (W // 2, 650), "Two own boards, designed in KiCad.", inter(24, 600), (*rgb(INK), int(255 * a)), anchor="m")


def main():
    fetch_brand()
    assert FRAMES, "render the frames first"
    bg = backdrop()
    mark = wordmark(height=44)
    ribbon = gradient((W, 10)).convert("RGBA")
    n = len(FRAMES)
    total = INTRO + n + PCB + OUTRO
    pcb_dir = OUT / 'demo-pcb'
    pics = [
        (solid(pcb_dir / 'main.png'), 'Mainboard', 'ESP32-S3 · servo ports · power', 820, 640),
        (solid(pcb_dir / 'face.png'), 'Faceboard', 'OLED + ToF sensor on one carrier', 280, 400),
    ]
    tmp = Path(tempfile.mkdtemp())

    for k in range(total):
        i = min(max(k - INTRO, 0), n - 1)
        im = bg.copy()
        if INTRO + n <= k < INTRO + n + PCB:
            pass
        else:
            robot = Image.open(FRAMES[i]).convert("RGBA")
            im.alpha_composite(robot)
        im.alpha_composite(ribbon, (0, H - 10))
        im.alpha_composite(mark, (60, 36))
        d = ImageDraw.Draw(im)
        draw_text(d, (W - 60, 44), "C.R.A.B.B.Y.", mono(22, 600), rgb(MUTED), anchor="r")

        if k < INTRO:
            acronym(im, k)
        elif k < INTRO + n:
            j = k - INTRO
            f = n / 150
            caption(im, "22 servos. One printed chassis.", "Almost no glue: thread-forming screws and pegs.", fade(j, 4, int(44 * f), 8))
            caption(im, "Poka-yoke by design", "Keyed pockets and an asymmetric board: parts fit one way only.", fade(j, int(48 * f), int(76 * f), 8))
            caption(im, "Two boards, one face", "OLED and time-of-flight sensor on a single carrier PCB.", fade(j, int(78 * f), int(102 * f), 8))
            caption(im, "Back together in minutes", "Legs first, test each stage, canopy last.", fade(j, int(108 * f), n, 8))
        elif k < INTRO + n + PCB:
            pcb_scene(im, k - INTRO - n, pics)
        else:
            e = k - INTRO - n - PCB
            a = min(1.0, (e + 1) / 10)
            layer = Image.new("RGBA", im.size, (*rgb(CANVAS), int(235 * a)))
            im.alpha_composite(layer)
            big = wordmark(height=120)
            im.alpha_composite(big, ((W - big.width) // 2, 190))
            dd = ImageDraw.Draw(im)
            draw_text(dd, (W // 2, 380), "Built to be built.", sora(56, 800), (*rgb(INK), int(255 * a)), tracking=-0.03, anchor="m")
            draw_text(dd, (W // 2, 462), "Keyed parts, no glue, a build guide you can follow.", inter(26, 500), (*rgb(MUTED), int(255 * a)), anchor="m")
            x0 = W // 2 - 205
            for tag in ("#robotics", "#3dprinting", "#embedded"):
                w, _ = pill(dd, (x0, 540), tag)
                x0 += w + 14
        im.convert("RGB").save(tmp / f"{k:04d}.png")

    out = OUT / "Crabby-Assembly-LinkedIn.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "%04d.png"),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart", str(out)],
        check=True,
    )
    print("saved", out, total / FPS, "s")


if __name__ == "__main__":
    main()
