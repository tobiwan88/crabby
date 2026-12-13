"""Show one four-second C replay per direction, then two open-loop sketches."""
import subprocess

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import PchipInterpolator

from joy_sim import rollout, target
from walk import CAD, CFG, DIR, OUT, an


def sketches():
    # Diagonal travel and a unilateral, slow rising / quick returning claw wave.
    diagonal = an.locomotion("diagonal", 0, -35, CFG["stride_mm"], CFG["lift_mm"], 2)
    diagonal["arms"] = [np.radians([-6, -8, 6, -8])]*100
    wave = an.locomotion("fiddler", 0, 0, 0, 0, 2)
    arc = PchipInterpolator([0, .35, 1.15, 1.45, 1.8, 2],
                            [[-8, 0], [1, -6], [2, -26], [-6, -28], [-10, -5], [-8, 0]])
    wave["arms"] = [np.radians([*arc(i/an.RATE), 7, -4]) for i in range(100)]
    m = mj.MjModel.from_xml_path(str(OUT/"walk.xml"))
    for clip in (diagonal, wave):
        ref = target(an.solve_clip(clip))
        states, _, _ = rollout(m, np.tile(ref, (2, 1)), 0)
        yield states


def main():
    clips = [np.load(OUT/f"{name}.npz")["qpos"] for name in DIR] + list(sketches())
    titles = ["Vorwärts", "Rückwärts", "Seitwärts links", "Seitwärts rechts",
              "Diagonalschritt", "Winken der Winkerkrabbe"]
    m = mj.MjModel.from_xml_path(str(CAD/"crabby.xml"))
    d = mj.MjData(m)
    cam = mj.MjvCamera()
    cam.type = mj.mjtCamera.mjCAMERA_FREE
    cam.azimuth, cam.elevation, cam.distance = 73, -33, .36
    m.vis.global_.fovy = 47
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 23, index=1)
    small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x552",
           "-r", "25", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
           "-movflags", "+faststart", str(OUT/"Crabby-Walk.mp4")]
    with mj.Renderer(m, 480, 720) as renderer, subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i, (title, states) in enumerate(zip(titles, clips)):
            cam.lookat[:] = [*np.mean(states[:, :2], axis=0), .033]
            for f, q in enumerate(states[::2]):
                d.qpos[:] = q
                mj.mj_forward(m, d)
                renderer.update_scene(d, camera=cam)
                frame = Image.new("RGB", (720, 552), "#102339")
                frame.paste(Image.fromarray(renderer.render()), (0, 68))
                draw = ImageDraw.Draw(frame)
                color = "#80cfbf" if i<4 else "#ffb64f"
                draw.text((24, 21), f"0{i+1}   /   {title}", fill=color, font=font, anchor="lm")
                label = "PPO  ·  INT8  ·  IMU" if i<4 else "Bewegungsstudie  ·  ohne Policy"
                if i==1:
                    label = "PPO  ·  INT8  ·  ohne IMU-Korrektur"
                draw.text((24, 48), label, fill="white", font=small, anchor="lm")
                draw.text((696, 32), "CRABBY    /    MuJoCo", fill="white", font=small, anchor="rm")
                draw.rectangle((0, 548, 720*(f+1)/100, 551), fill=color)
                proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError("video encode failed")


if __name__ == "__main__":
    main()
