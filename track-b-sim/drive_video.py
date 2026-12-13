"""CAD replay of the actual C commands on the held-out 3 mm height field."""
import subprocess
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from drive import OUT, ground, terrain
from walk import CAD

SHOTS = [
    ("turn_left", "Drehung links"), ("turn_right", "Drehung rechts"),
    ("reverse", "Tempowechsel & Rückwärtsgang"), ("switch", "Seitenwechsel"),
    ("curve", "S-Kurve"), ("sprint_left", "Ghost Crab Sprint"),
    ("startle_right", "Ducken & Ausweichen"), ("drum", "Scherentrommeln"),
    ("wave", "Winkerkrabbe"), ("stabilize", "Körper stabilisieren"),
]
FONT = "/System/Library/Fonts/Helvetica.ttc"
TITLE = ImageFont.truetype(FONT, 25, index=1)
TEXT = ImageFont.truetype(FONT, 16)
SMALL = ImageFont.truetype(FONT, 14, index=1)


def scene(seed, height):
    root = ET.parse(CAD/"crabby.xml").getroot()
    root.find("compiler").set("meshdir",str(CAD))
    ground(root)
    asset = root.find("asset")
    ET.SubElement(asset,"texture",type="skybox",builtin="gradient",rgb1=".07 .14 .21",
                  rgb2=".15 .23 .27",width="128",height="768")
    ET.SubElement(asset,"texture",name="tiles",type="2d",builtin="checker",
                  rgb1=".19 .25 .29",rgb2=".22 .29 .33",width="128",height="128")
    ET.SubElement(asset,"material",name="floor",texture="tiles",texrepeat="8 8",specular="0.05")
    root.find("worldbody/geom").set("material","floor")
    m = mj.MjModel.from_xml_string(ET.tostring(root,encoding="unicode"))
    terrain(m,seed,height)
    m.vis.global_.fovy = 47
    return m


def main():
    first = np.load(OUT/"turn_left.npz")
    m = scene(int(first["seed"]),float(first["height"]))
    d = mj.MjData(m)
    cam = mj.MjvCamera()
    cam.type = mj.mjtCamera.mjCAMERA_FREE
    cam.azimuth, cam.elevation = 77, -32
    cmd = ["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","720x592",
           "-r","25","-i","-","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
           "-movflags","+faststart",str(OUT/"Crabby-Drive.mp4")]
    with mj.Renderer(m,480,720) as renderer, subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,(name,title) in enumerate(SHOTS,1):
            clip = np.load(OUT/f"{name}.npz")
            assert clip["seed"]==first["seed"] and clip["height"]==first["height"]
            states, twist = clip["qpos"], clip["twist"]
            cam.lookat[:] = [*np.mean(states[:,:2],axis=0),.024]
            cam.distance = .39 if name.startswith("sprint") else .355 if np.ptp(states[:,:2],axis=0).max()>.03 else .31
            if name in ("wave","drum"):
                cam.distance = .285
            for f in range(0,len(states),2):
                d.qpos[:] = states[f]
                mj.mj_forward(m,d)
                renderer.update_scene(d,camera=cam)
                frame = Image.new("RGB",(720,592),"#102339")
                frame.paste(Image.fromarray(renderer.render()),(0,68))
                draw = ImageDraw.Draw(frame)
                mint = "#80cfbf"
                draw.text((22,33),f"{i:02}   /   {title}",fill=mint,font=TITLE,anchor="lm")
                draw.text((698,33),"CRABBY   /   MuJoCo",fill="white",font=SMALL,anchor="rm")
                vx,vy,w = twist[max(0,f-14):f+1].mean(0)
                if name.startswith("turn"):
                    a = np.degrees(np.arctan2(d.xmat[1,3],d.xmat[1,0]))
                    info = f"Drehwinkel   {a:+.1f}°"
                elif name in ("wave","drum"):
                    info = "Scherenhub   " + "   /   ".join(f"{-np.degrees(q):.0f}°" for q in states[f,[26,28]])
                elif name=="stabilize":
                    info = f"Rumpfneigung   {np.degrees(np.arccos(np.clip(d.xmat[1,8],-1,1))):.2f}°"
                else:
                    info = f"Tempo   {np.hypot(vx,vy):.0f} mm/s"
                draw.text((22,568),info,font=TEXT,fill="white",anchor="lm")
                draw.text((698,568),"INT8   /   IMU   /   Bodenprofil 3 mm",font=SMALL,fill=mint,anchor="rm")
                draw.rectangle((0,588,720*(f+2)/len(states),591),fill="#ffb64f")
                proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError("video encode failed")


if __name__ == "__main__":
    main()
