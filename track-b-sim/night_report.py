"""Render held-out trajectories on their exact terrain and package the exported actor."""
import argparse
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET
import zipfile

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from drive_video import TITLE, SMALL, TEXT
from walk import CAD
from night_env import an

TITLES={"sneak":"Schleichgang","sleep":"Ruhepose","threat":"Imponierpose",
        "peek":"Neugieriger Blick","orbit":"Orbit Walk","recover":"Ausgleichsschritt",
        "terrain":"Hindernisschritt"}


def scene(folder,clip,skill,stage):
    root=ET.parse(CAD/"crabby.xml").getroot()
    root.find("compiler").set("meshdir",str(CAD))
    side=int(clip["side"])
    xml=f"bar_{int(clip['stage'])}_{side}.xml" if skill=="terrain" else "night.xml"
    source=ET.parse(folder/xml)
    asset=root.find("asset")
    asset.append(source.find("asset/hfield"))
    ET.SubElement(asset,"texture",type="skybox",builtin="gradient",rgb1=".07 .14 .21",
                  rgb2=".15 .23 .27",width="128",height="768")
    ET.SubElement(asset,"texture",name="tiles",type="2d",builtin="checker",
                  rgb1=".19 .25 .29",rgb2=".22 .29 .33",width="128",height="128")
    ET.SubElement(asset,"material",name="floor",texture="tiles",texrepeat="9 9",specular="0.05")
    floor=root.find("worldbody/geom")
    floor.attrib=dict(source.find("worldbody/geom").attrib,material="floor")
    if skill=="terrain":
        root.find("worldbody").append(source.find(".//geom[@name='bar']"))
    if skill=="orbit":
        ET.SubElement(root.find("worldbody"),"geom",type="cylinder",size=".016 .024",
                      pos=f"0 {-float(clip['radius'])/1000} .024",rgba=".96 .54 .18 1",
                      contype="0",conaffinity="0")
    m=mj.MjModel.from_xml_string(ET.tostring(root,encoding="unicode"))
    rng=np.random.default_rng(int(clip["seed"])+941)
    rng.uniform(135,220)
    rng.integers(30,61)
    rng.uniform(.8,1.)
    z=gaussian_filter(rng.normal(size=(33,33)),.85)
    m.hfield_data[:]=((z-z.min())/np.ptp(z)*stage["rough_mm"]/6).ravel()
    m.vis.global_.fovy=47
    return m


def render(folder,preview):
    run=json.loads((folder/"run.json").read_text())
    rows=json.loads((folder/"holdout.json").read_text())["rows"]
    name="Vorschau.mp4" if preview else "Crabby-Nachtlauf.mp4"
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","720x592",
         "-r","25","-i","-","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
         "-movflags","+faststart",str(folder/name)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,(skill,title) in enumerate(TITLES.items(),1):
            path=folder/f"{skill}_1.npz"
            if not path.exists():
                continue
            clip=np.load(path)
            row=next(r for r in rows if r["skill"]==skill and r["side"]==1)
            stage=run["settings"]["stages"][int(clip["stage"])]
            m=scene(folder,clip,skill,stage)
            d=mj.MjData(m)
            cam=mj.MjvCamera()
            cam.type=mj.mjtCamera.mjCAMERA_FREE
            cam.azimuth,cam.elevation,cam.distance=72,-27,.30
            cam.lookat[:]=[0,0,.03]
            if skill=="orbit":
                cam.azimuth,cam.elevation,cam.distance=32,-62,.43
                cam.lookat[:]=[.02,-.05,.03]
            if skill in ("terrain","recover"):
                cam.azimuth,cam.elevation,cam.distance=112,-22,.335
                cam.lookat[:]=[.03,0,.03]
            states=clip["qpos"]
            with mj.Renderer(m,480,720) as renderer:
                for f in range(0,len(states),2):
                    d.qpos[:]=states[f]
                    mj.mj_forward(m,d)
                    renderer.update_scene(d,camera=cam)
                    frame=Image.new("RGB",(720,592),"#102339")
                    frame.paste(Image.fromarray(renderer.render()),(0,68))
                    draw=ImageDraw.Draw(frame)
                    draw.text((22,33),f"{i:02}   /   {title}",fill="#80cfbf",font=TITLE,anchor="lm")
                    tag="KURZTEST" if preview else "NACHTLAUF"
                    draw.text((698,33),f"CRABBY   /   {tag}",fill="white",font=SMALL,anchor="rm")
                    text=f"Bodenprofil   {stage['rough_mm']} mm"
                    if skill=="recover" and row["push_frame"]<=f<row["push_frame"]+12:
                        text="Seitlicher Schubs"
                    if skill=="terrain":
                        text=f"Hindernis   {stage['ridge_mm']} mm"
                    if skill=="orbit":
                        text=f"Zielradius   {float(clip['radius']):.0f} mm"
                    draw.text((22,568),text,font=TEXT,fill="white",anchor="lm")
                    draw.text((698,568),"MuJoCo   /   50 Hz",font=SMALL,fill="#80cfbf",anchor="rm")
                    draw.rectangle((0,588,720*(f+2)/len(states),591),fill="#ffb64f")
                    proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError("video encode failed")
    print(folder/name)


def package(folder):
    with zipfile.ZipFile(folder/"Crabby-Nachtlauf.zip","w",zipfile.ZIP_DEFLATED) as z:
        for pattern in ("*.json","*.jsonl","*.xml","*.npz","*.onnx","*.h","stage-*.pt"):
            for path in folder.glob(pattern):
                z.write(path,path.name)
        for path in [an.root/"docs/night.md",*Path(__file__).parent.glob("night*.py"),
                     *(an.root/"track-c-hw-fw/joy-s3/main").glob("night_actor.*")]:
            z.write(path,path.name)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args()
    render(args.folder,args.preview)
    if not args.preview:
        package(args.folder)
