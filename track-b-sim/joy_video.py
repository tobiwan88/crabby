"""Render synced videos, then score decoded pixels without titles or timing cues."""
import json
import subprocess
import wave
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import mujoco as mj
from PIL import Image, ImageDraw

import animations_audio as music
import animations_video as v
from joy_sim import OUT

FF = ["ffmpeg", "-loglevel", "error", "-y"]
NAMES = ["target", "sim0", "sim-2", "sim-4", "sim-6", "learned", "esp32"]


def render(name):
    data = np.load(OUT / f"{name}.npz")
    cmd = FF + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x480", "-r", "25", "-i", "-",
                "-c:v", "libx264", "-threads", "2", "-crf", "15", "-pix_fmt", "yuv420p", str(OUT / f"{name}.mp4")]
    model = mj.MjModel.from_xml_path(str(OUT / "crabby.xml"))
    state = mj.MjData(model)
    with mj.Renderer(model, 480, 720) as renderer, subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for q in data["qpos"][::2]:
            state.qpos[:] = q
            mj.mj_forward(model, state)
            renderer.update_scene(state, camera="front")
            proc.stdin.write(renderer.render().tobytes())
    if proc.returncode:
        raise RuntimeError(name)
    return name


def decode(name):
    raw = subprocess.check_output(FF + ["-i", str(OUT / f"{name}.mp4"), "-vf", "scale=360:240",
                                        "-pix_fmt", "gray", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(600, 240, 360)


def compare():
    target = decode("target")
    scores = {}
    for name in NAMES[1:] + ["frozen", "late"]:
        video = target[:1] if name == "frozen" else np.roll(target, 5, axis=0) if name == "late" else decode(name)
        errors = np.abs(video.astype(np.int16)-target).mean(axis=(1, 2))
        scores[name] = dict(train=float(errors[:480].mean()), test=float(errors[480:].mean()),
                            full=float(errors.mean()))
    print(scores)
    (OUT / "pixels.json").write_text(json.dumps(scores, indent=2))
    return min(NAMES[1:], key=lambda name: scores[name]["train"])


def soundtrack():
    music.drop(0)
    music.drop(9.6)
    for i, note in enumerate((0, 4, 7, 9, 7, 2, 12, 12)):
        t = 19.2 + i*.6
        music.put(music.kick(), t, .85)
        music.put(music.bass(music.hz(-24), .45), t, .55)
        music.put(music.bell(music.hz(note+12)), t, .4)
        if i < 6:
            music.put(music.clap(), t+.3, .35)
    stereo = np.tanh(np.stack([music.L, music.R], 1)[:24*music.SR]*.9)
    stereo[-22050:] *= np.linspace(1, 0, 22050)[:, None]
    with wave.open(str(OUT / "joy.wav"), "wb") as file:
        file.setparams((2, 2, music.SR, 0, "NONE", ""))
        file.writeframes((stereo*29000).astype("<i2").tobytes())


def present(best):
    subprocess.run(FF + ["-i", "target.mp4", "-i", "joy.wav", "-c:v", "copy", "-c:a", "aac",
                         "Freudentanz.mp4"], cwd=OUT, check=True)
    banner = Image.new("RGB", (1440, 72), v.INK)
    draw = ImageDraw.Draw(banner)
    for x, label, color in [(36, "01   /   Tanzvorlage", v.MINT), (756, "02   /   MuJoCo", v.PEACH)]:
        draw.text((x, 36), label, font=v.font(13, True), anchor="lm", fill=color)
    draw.text((1404, 36), dict(learned="Lernmodell", esp32="ESP32-S3  /  INT8").get(best, f"Hüftkorrektur   {best[3:]}°"),
              font=v.font(10), anchor="rm", fill=v.CREAM)
    banner.save(OUT / "header.png")
    subprocess.run(FF + ["-i", "target.mp4", "-i", best+".mp4", "-i", "header.png", "-i", "joy.wav",
                         "-filter_complex", "[0:v][1:v]hstack[pair];[2:v][pair]vstack[out]",
                         "-map", "[out]", "-map", "3:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                         "-crf", "16", "-c:a", "aac", "-t", "24", f"Vergleich-{best}.mp4"], cwd=OUT, check=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        for result in pool.map(render, NAMES):
            print(result, flush=True)
    soundtrack()
    best = compare()
    present("esp32")
    if best != "esp32":
        present(best)
