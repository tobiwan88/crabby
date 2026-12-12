"""Render every reference animation in Blender and stitch them into Animations-Blender.mp4.

    .venv/bin/python track-b-sim/animations_render.py [--samples 48] [--only dance]

Needs blender and ffmpeg on PATH, and track-a-cad/out/blender_motion.json from animations.py.
Do not run it while animations_cad.py is rebuilding the assembly, which rewrites Crabby.glb.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
out = root / "track-a-cad/out"
FPS, W, H = 25, 1280, 720
SS = 2
PLAN = [  # clip, loops, title, subtitle
    ("walk_forward_wave", 1, "Walk forward · wave gait", "One foot at a time · 24 mm stride · first gait for the test fixture"),
    ("walk_forward_tripod", 3, "Walk forward · tripod gait", "Two alternating tripods · 24 mm stride · show gait"),
    ("crab_left_wave", 1, "Crab walk · wave gait", "Sideways to the robot's left · claws turned in to clear the front legs"),
    ("crab_left_tripod", 3, "Crab walk · tripod gait", "Sideways, two alternating tripods · highest hip load of the set"),
    ("dance", 2, "Small crab dance", "16 beats at 100 BPM · feet stay planted, one foot taps at a time"),
]
FIGURES = [(1, "Hello bob"), (5, "Sideways shimmy"), (9, "Clack and wiggle"), (13, "Ripple and button")]
font = lambda s, bold=False: ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", int(s * SS), index=1 if bold else 0)
F_T, F_S, F_B = font(30, True), font(16), font(22, True)
INK, SOFT = (17, 31, 53), (255, 246, 230)


def caption(img, title, sub, extra=None):
    img = img.convert("RGB").resize((W * SS, H * SS), Image.LANCZOS)
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    d.rounded_rectangle([24 * SS, 22 * SS, (24 + 12 + max(len(sub) * 8.4, len(title) * 17)) * SS, 96 * SS], 14 * SS, fill=(*SOFT, 205))
    img = Image.alpha_composite(img.convert("RGBA"), over)
    d = ImageDraw.Draw(img)
    d.text((38 * SS, 30 * SS), title, fill=INK, font=F_T)
    d.text((38 * SS, 68 * SS), sub, fill=(56, 82, 106), font=F_S)
    if extra:
        d.rounded_rectangle([24 * SS, (H - 70) * SS, 330 * SS, (H - 24) * SS], 14 * SS, fill=(*SOFT, 205))
        d.text((40 * SS, (H - 62) * SS), extra, fill=INK, font=F_B)
    return img.convert("RGB").resize((W, H), Image.LANCZOS)


def beat_label(k, per_loop, beat_s=0.6):
    f = (k % per_loop) * 2  # source frames at 50 Hz
    beat = f / 50 / beat_s % 16 + 1
    fig = [name for start, name in FIGURES if beat >= start][-1]
    return f"{fig} · beat {int(beat)}"


def main():
    samples = sys.argv[sys.argv.index("--samples") + 1] if "--samples" in sys.argv else "48"
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    movie = out / ("Animations-Blender-" + only + ".mp4" if only else "Animations-Blender.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(movie)], stdin=subprocess.PIPE)
    for clip, loops, title, sub in PLAN:
        if only and clip != only:
            continue
        folder = out / "frames" / clip
        shutil.rmtree(folder, ignore_errors=True)
        cmd = ["blender", "-b", "-P", str(Path(__file__).parent / "animations_blender.py"), "--", "--clip", clip, "--loops", str(loops), "--samples", samples]
        done = subprocess.run(cmd, capture_output=True, text=True)
        frames = sorted(folder.glob("f_*.png"))
        if done.returncode or not frames:
            sys.exit(done.stdout[-3000:] + done.stderr[-3000:])
        per_loop = len(frames) // loops
        for k, fr in enumerate(frames):
            extra = beat_label(k, per_loop) if clip == "dance" else None
            ff.stdin.write(caption(Image.open(fr), title, sub, extra).tobytes())
        print(clip, len(frames), "frames", flush=True)
    ff.stdin.close()
    ff.wait()
    print(movie)


if __name__ == "__main__":
    main()
