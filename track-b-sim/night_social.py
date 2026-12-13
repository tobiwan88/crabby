"""Render the English X cut of the December 12 overnight replay."""

from brand import (
    CANVAS,
    MUTED,
    INK,
    COBALT,
    EMERALD,
    wordmark,
    gradient,
    draw_text,
    sora,
    inter,
    mono,
    fetch_brand,
)
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import subprocess
from animations_audio import (
    put,
    hz,
    bass,
    kick,
    hat,
    clap,
    marimba,
    pluck,
    bell,
    SR,
    L,
    R,
)
import os, wave, tempfile

if __name__ == "__main__":
    fetch_brand()
    os.chdir(Path(__file__).resolve().parents[1] / "track-a-cad/out/night-20261212")

    cuts = [
        (2, "7 moves overnight.", "45.86 million training steps"),
        (5, "Still standing.", "Recovery step triggered in 20 ms"),
        (6, "Up and over.", "Cleared a 6 mm bar without touching it"),
        (4, "Eyes on the target.", "Orbiting a preset target"),
        (0, "Shhh…", "Sneak mode · 4 mm lower"),
        (3, "What’s that?", "Curious peek · 2° tilt"),
        (2, "Claws up!", "Threat pose · claws raised 26°"),
        (1, "Good night.", "38 test runs · 0 falls"),
    ]
    for i, k in enumerate([0, 4, 7, 12]):
        put(pluck(hz(k), 0.5), i * 0.2, 0.36)
    for i in range(7):
        t = 1.6 + i * 3.2
        root = [0, -3, 5, 0, -3, 5, 0][i]
        for j in range(8):
            b = t + j * 0.4
            if i == 6 and j > 0:
                break
            if j in [0, 3, 4, 6]:
                put(kick(), b, 0.65)
            if j in [2, 6]:
                put(clap(), b, 0.45)
            put(hat(), b + 0.2, 0.14)
            if j in [0, 3, 4, 7]:
                put(bass(hz(root - 24 + (7 if j == 7 else 0)), 0.36), b, 0.55)
        for j, k in enumerate(
            [0, 7, 12, 16, 14, 7, 12, 7] if i % 2 == 0 else [12, 7, 4, 7, 14, 12, 7, 4]
        ):
            if i == 6:
                break
            put(
                marimba(hz(root + k), 0.45),
                t + [0, 0.3, 0.6, 1, 1.6, 1.9, 2.2, 2.8][j],
                0.32,
                (-1) ** j * 0.25,
            )
    for j, k in enumerate([12, 7, 4, 0]):
        put(bell(hz(k), 2.2), 20.8 + j * 0.4, 0.35)
    m = np.tanh(np.stack([L, R], 1)[: SR * 24] * 1.3) * 0.89
    m[-SR:] *= np.linspace(1, 0, SR)[:, None] ** 2
    tmp = tempfile.TemporaryDirectory()
    wav = tmp.name + "/music.wav"
    with wave.open(wav, "wb") as w:
        w.setparams((2, 2, SR, 0, "NONE", "NONE"))
        w.writeframes((m * 32767).astype("<i2").tobytes())
    raw = np.frombuffer(
        subprocess.check_output(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-i",
                "Crabby-Nachtlauf.mp4",
                "-vf",
                "crop=720:480:0:68",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ]
        ),
        np.uint8,
    ).reshape(560, 480, 720, 3)
    base = Image.new("RGB", (1080, 1080), CANVAS)
    d = ImageDraw.Draw(base)
    logo = wordmark(51)
    base.paste(logo, (38, 40), logo)
    d.line((264, 36, 264, 95), "#CDC9CC", 2)
    draw_text(d, (293, 33), "C.R.A.B.B.Y.", sora(49), INK, -0.035)
    d.ellipse((702, 57, 719, 74), EMERALD)
    d.text((1032, 65), "MuJoCo Simulation", font=mono(29, 550), anchor="rm", fill=INK)
    strip = gradient((1080, 10))
    base.paste(strip, (0, 126))
    cmd = (
        "ffmpeg -loglevel error -y -f rawvideo -s 1080x1080 -pix_fmt rgb24 -r 25 -i - -i".split()
        + [wav]
        + "-c:v libx264 -preset fast -crf 16 -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 192k Crabby-TRMK-X-EN.mp4".split()
    )
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, (idx, title, sub) in enumerate(cuts):
        bg = base.copy()
        d = ImageDraw.Draw(bg)
        f = sora(78)
        draw_text(d, (48, 872), title, f, INK, -0.04)
        d.text((52, 983), sub, font=inter(39, 550), fill=MUTED)
        if i:
            d.text(
                (1025, 920), f"{i:02}/07", fill=COBALT, font=mono(38, 600), anchor="rm"
            )
        n = 80 if i else 40
        for j in range(n):
            frame = bg.copy()
            shot = Image.fromarray(raw[idx * 80 + j])
            z = (
                (1.68 - 0.45 * j / n)
                if not i
                else [1, 1.15, 1.15, 1, 1.05, 1.18, 1.1, 1.13][i]
                + (0.07 * j / n if i != 3 else 0)
            )
            x = 360
            y = 240
            if i in (1, 2):
                y = 252
            if i == 5:
                y = 221
            crop = (x - 360 / z, y - 240 / z, x + 360 / z, y + 240 / z)
            frame.paste(
                shot.resize((1080, 720), Image.Resampling.LANCZOS, box=crop), (0, 136)
            )
            if i:
                dr = ImageDraw.Draw(frame)
                for k in range(7):
                    a = 50 + 141 * k
                    dr.rounded_rectangle((a, 1050, a + 131, 1057), 3, "#DFDCE1")
                    r = min(1, max(0, i - 1 - k + (j + 1) / n))
                    if r:
                        dr.rounded_rectangle(
                            (a, 1050, a + 131 * r, 1057),
                            3,
                            INK if k < i - 1 else COBALT,
                        )
            p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
