"""Render the reference animations to track-a-cad/out/Animations.mp4 (needs ffmpeg).

Draws the solved poses from animations.py with PIL, same iso view as the HTML viewer.
Run with .venv/bin/python. No actuator commands.
"""

import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import animations as an  # noqa: E402

W, H, SS, FPS = 1280, 720, 2, 25
BG, GRID, INK, OCEAN = (255, 246, 230), (226, 210, 178), (17, 31, 53), (56, 82, 106)
MINT, PEACH, HONEY, CREAM, GLOW = (128, 207, 192), (255, 150, 119), (255, 182, 79), (255, 228, 178), (128, 250, 255)
LOOPS = {"walk_forward_wave": 2, "walk_forward_tripod": 4, "crab_left_wave": 2, "crab_left_tripod": 4, "dance": 1}
TITLES = {
    "walk_forward_wave": "Walk forward · wave gait",
    "walk_forward_tripod": "Walk forward · tripod gait",
    "crab_left_wave": "Crab walk, to the robot's left · wave gait",
    "crab_left_tripod": "Crab walk, to the robot's left · tripod gait",
    "dance": "Small crab dance · 16 beats at 100 BPM",
}
font = lambda s, bold=False: ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", int(s * SS), index=1 if bold else 0)
F_T, F_S, F_L = font(26, True), font(15), font(12, True)


def mix(c, a, bg=BG):
    return tuple(int(c[i] * a + bg[i] * (1 - a)) for i in range(3))


class Cam:
    def __init__(self, target, az=-0.62, el=0.5, dist=400):
        ce, se = math.cos(el), math.sin(el)
        self.eye = np.array([target[0] + dist * ce * math.sin(az), target[1] - dist * ce * math.cos(az), 28 + dist * se])
        f = np.array([target[0], target[1], 28]) - self.eye
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0, 0, 1])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.k = min(W, H * 1.35) * 1.38 * SS

    def __call__(self, p):
        d = np.asarray(p, float) - self.eye
        z = d @ self.f
        s = self.k / z
        return (W * SS / 2 + (d @ self.r) * s, H * SS * 0.52 - (d @ self.u) * s, z, s)


def ring(w, h, r, n=5):
    pts, cx, cy = [], w / 2 - r, h / 2 - r
    for sx, sy, q in ((1, -1, 0), (-1, -1, 1), (-1, 1, 2), (1, 1, 3)):
        for i in range(n + 1):
            a = math.pi / 2 * (q + i / n)
            pts.append((sx * cx + r * math.cos(a), sy * cy + r * math.sin(a)))
    return pts


DIM = an.cfg["body"]
SHELL = dict(
    belly=[(x, y, DIM["floor"]) for x, y in ring(DIM["x"], DIM["y"], 16)],
    c0=[(x, y, 53) for x, y in ring(DIM["cap_x"], DIM["cap_y"], 27)],
    c1=[(x, y, 72) for x, y in ring(DIM["cap_x"] * 0.84, DIM["cap_y"] * 0.84, 24)],
    c2=[(x, y, 86) for x, y in ring(DIM["cap_x"] * 0.5, DIM["cap_y"] * 0.5, 20)],
)


def scene(cam, F, shift, loop, falls, t_now, dur, name):
    """Return depth-sorted draw calls for one frame."""
    P = []
    off = np.asarray(shift) * loop
    pos = np.array(F["pos"]) + off
    rot = np.array(F["rot"]).reshape(3, 3)
    world = lambda p: pos + rot @ np.asarray(p, float)

    def line(a, b, w, col):
        A, B = cam(a), cam(b)
        P.append(((A[2] + B[2]) / 2, "line", (A[:2], B[:2], max(1.5, w * (A[3] + B[3]) / 2), col)))

    def dot(p, r, col):
        A = cam(p)
        P.append((A[2] - 0.5, "dot", (A[:2], max(1.5, r * A[3]), col)))

    def poly(pts, fill, outline, w=1.2, bias=0.0):
        Q = [cam(p) for p in pts]
        P.append((sum(q[2] for q in Q) / len(Q) + bias, "poly", ([q[:2] for q in Q], fill, outline, w * SS)))

    def label(p, s):
        A = cam(p)
        P.append((A[2] - 2, "text", (A[:2], s)))

    # footprints
    if loop >= 0 and falls:
        for k in range(3):
            c = loop - k
            if c < 0:
                continue
            for ft, x, y in falls:
                age = (t_now - (c * dur + ft)) / (dur * 2.4)
                if 0 <= age < 1:
                    dot([x + shift[0] * c, y + shift[1] * c, 0], 4.5, mix(OCEAN, 0.5 * (1 - age)))
    for i, name_ in enumerate(an.legs):
        L = np.array(F["legs"][i]).reshape(4, 3) + [off[0], off[1], 0]
        hip, pitch, knee, ctr = L
        sw = F["swing"][i]
        col = PEACH if sw else MINT
        line(hip, pitch, 7.5, OCEAN), line(pitch, knee, 10, OCEAN), line(knee, ctr, 10, OCEAN)
        line(hip, pitch, 5.2, col), line(pitch, knee, 7.8, col), line(knee, ctr, 7.8, col)
        for j in (pitch, knee):
            dot(j, 5.4, OCEAN), dot(j, 3.2, (255, 253, 248))
        u = (ctr - hip)[:2]
        u = u / (np.linalg.norm(u) or 1)
        circ = [ctr + an.R * np.array([math.cos(a) * u[0], math.cos(a) * u[1], math.sin(a)]) for a in np.arange(0, 6.3, 0.45)]
        poly(circ, mix(PEACH if sw else MINT, 0.35), OCEAN)
        g = [ctr[0], ctr[1], 0]
        dot(g, 3.5, mix(INK, 0.18)) if sw else dot(g, 3, PEACH)
        label([pitch[0], pitch[1], pitch[2] + 9], name_)
    for A in F["arms"]:
        A = np.array(A).reshape(11, 3) + [off[0], off[1], 0]
        line(A[0], A[1], 6, OCEAN), line(A[0], A[1], 3.6, HONEY)
        line(A[1], A[2], 7, OCEAN), line(A[1], A[2], 4.6, HONEY)
        dot(A[1], 5, OCEAN)
        cn = A[3:]
        for f in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            poly([cn[k] for k in f], mix(PEACH, 0.55), OCEAN, 1.1)
    bl, c0, c1, c2 = (np.array([world(p) for p in SHELL[k]]) for k in ("belly", "c0", "c1", "c2"))
    poly(bl, mix(CREAM, 0.55), OCEAN, 1.4, 40)
    poly(c0, None, mix(OCEAN, 0.7), 1.1)
    poly(c1, None, mix(OCEAN, 0.6), 1.1)
    poly(c2, mix(CREAM, 0.35), mix(OCEAN, 0.8), 1.1, -20)
    for i in range(0, len(c0), 3):
        line(c0[i], c1[min(i, len(c1) - 1)], 0.6, mix(OCEAN, 0.35))
    fy, fz = -DIM["cap_y"] / 2 * 0.98, 68
    poly([world(p) for p in ((-19, fy, fz - 11), (19, fy, fz - 11), (19, fy, fz + 11), (-19, fy, fz + 11))], mix(INK, 0.92), OCEAN, 1.2, -30)
    for x in (-5.7, 5.7):
        dot(world([x, fy - 0.5, fz + 1]), 2.8, GLOW)
    for x in (-15, 15):
        line(world([x, -6, 86]), world([x * 1.1, -8, 99]), 2.4, PEACH)
    P.sort(key=lambda p: -p[0])
    return P


def frame_image(cam, P, center, title, sub, F, t, dur, clip):
    img = Image.new("RGB", (W * SS, H * SS), BG)
    d = ImageDraw.Draw(img)
    g, span = 20, 14
    cx, cy = round(center[0] / g) * g, round(center[1] / g) * g
    for i in range(-span, span + 1):
        col = mix(GRID, 0.3 + 0.6 * (1 - abs(i) / (span + 1)))
        for a, b in (((cx + i * g, cy - span * g, 0), (cx + i * g, cy + span * g, 0)), ((cx - span * g, cy + i * g, 0), (cx + span * g, cy + i * g, 0))):
            d.line([*cam(a)[:2], *cam(b)[:2]], fill=col, width=SS)
    for _, kind, a in P:
        if kind == "line":
            p, q, w, col = a
            d.line([*p, *q], fill=col, width=int(w))
            r = w / 2
            for c in (p, q):
                d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=col)
        elif kind == "dot":
            p, r, col = a
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)
        elif kind == "poly":
            pts, fill, outline, w = a
            d.polygon([tuple(q) for q in pts], fill=fill)
            if outline:
                d.line([*(c for q in pts for c in q), *pts[0]], fill=outline, width=max(1, int(w)))
        else:
            p, s = a
            d.text(p, s, fill=INK, font=F_L, anchor="mm")
    d.text((36 * SS, 30 * SS), title, fill=INK, font=F_T)
    d.text((36 * SS, 66 * SS), sub, fill=OCEAN, font=F_S)
    # foot-contact strip: stance dark, swing peach, playhead
    x0, y0, w, rh = 36 * SS, (H - 150) * SS, 330 * SS, 18 * SS
    n = len(clip["frames"])
    for i, k in enumerate(an.legs):
        y = y0 + i * (rh + 3 * SS)
        d.text((x0 - 8 * SS, y + rh / 2), k, fill=OCEAN, font=F_L, anchor="rm")
        d.rectangle([x0, y, x0 + w, y + rh], fill=OCEAN)
        s = None
        for f in range(n + 1):
            sw = f < n and clip["frames"][f]["swing"][i]
            if sw and s is None:
                s = f
            if not sw and s is not None:
                d.rectangle([x0 + w * s / n, y, x0 + w * f / n, y + rh], fill=PEACH)
                s = None
    px = x0 + w * ((t % dur) / dur)
    d.line([px, y0 - 4 * SS, px, y0 + 6 * (rh + 3 * SS)], fill=INK, width=2 * SS)
    return img.resize((W, H), Image.LANCZOS)


def main():
    clips = an.build()
    out = an.out / "Animations.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    step = an.RATE // FPS
    for clip in clips:
        packed = dict(frames=an.pack(clip), swing=clip["swing"])
        frames = packed["frames"]
        shift = [float(v) for v in clip["loop_shift"]]
        dur = len(frames) / an.RATE
        falls = []
        for k, f in enumerate(frames):
            prev = frames[k - 1]
            for i in range(6):
                if not f["swing"][i] and prev["swing"][i]:
                    falls.append((k / an.RATE, f["legs"][i][9], f["legs"][i][10]))
        if not clip["locomotion"]:
            falls = []
        r = clip["report"]
        sub = f"{r['seconds']:.1f} s loop" + (f" · {r['speed_mm_s']} mm/s" if clip["locomotion"] else "") + f" · peak joint {max(r['peak_joint_deg_s'].values()):.0f} °/s · hip load {r['hip_kgf_cm']:.2f} kgf·cm of 0.8 stall"
        for loop in range(LOOPS[clip["name"]]):
            for k in range(0, len(frames), step):
                F = frames[k]
                t_now = loop * dur + k / an.RATE
                center = np.array(F["pos"]) + np.asarray(shift) * loop
                cam = Cam(center)
                P = scene(cam, F, shift, loop, falls, t_now, dur, clip["name"])
                img = frame_image(cam, P, center, TITLES[clip["name"]], sub, F, k / an.RATE, dur, packed)
                ff.stdin.write(img.tobytes())
        print(clip["name"], "done", flush=True)
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == "__main__":
    main()
