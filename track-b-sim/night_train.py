"""Time-bounded shared policy curriculum with restartable checkpoints and holdout trials."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

import mujoco as mj
import numpy as np
import torch
from torch import nn

from night_env import (CFG, STAGES, SKILLS, OLD, H, OBS, ACT, Episode, scenarios,
                       setup, make_bars, an, DRIVE, GAIT)
from night_model import Actor, teacher, atomic_json, save, export
from walk import CFG as RANDOMIZATION

ZONE=ZoneInfo("Europe/Berlin")


def stamp(t):
    return dt.datetime.fromtimestamp(t,ZONE).isoformat(timespec="seconds")


def prime(actor, stage):
    # Distill pose and foot targets, retaining the already learned stabilization rows.
    opt=torch.optim.Adam([actor.skip.weight],lr=.025)
    for _ in range(160):
        x=torch.zeros(256,OBS)
        k=torch.randint(0,len(scenarios(stage))+1,(256,))
        for i in range(len(scenarios(stage))):
            x[:,9+i]=(k==i).float()
        x[:,16]=torch.rand(256)
        x[:,17]=torch.sign(torch.randn(256))
        x[:,9:13]*=x[:,16:17]
        x[:,12]*=x[:,17]
        x[:,18]=torch.rand(256)*((k==5)|(k==6))
        x[:,19]=torch.rand(256)*(k==5)
        loss=(actor(x)[:,2:]-teacher(x)).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()


def update(actor, critic, opt, trials):
    p=CFG["ppo"]
    sigma=CFG["ppo"]["sigma"]
    frames=[]
    with torch.no_grad():
        for _ in range(H):
            x=torch.from_numpy(np.stack([e.obs() for e in trials]))
            mu=actor(x)
            a=mu+sigma*torch.randn_like(mu)
            r=torch.tensor([e.step(u)[0] for e,u in zip(trials,a.numpy())],dtype=torch.float32)
            frames.append((x,mu,a,r,critic(x).squeeze(-1)))
        x,old,a,reward,v=map(torch.stack,zip(*frames))
        adv=torch.zeros_like(v)
        gae=next_v=0
        for i in reversed(range(H)):
            gae=reward[i]+p["gamma"]*next_v-v[i]+p["gamma"]*p["lambda"]*gae
            adv[i],next_v=gae,v[i]
        returns=adv+v
        adv=(adv-adv.mean())/(adv.std()+1e-6)
    for _ in range(p["epochs"]):
        mean=actor(x)
        ratio=(((a-old)**2-(a-mean)**2).sum(-1)/(2*sigma**2)).clamp(-12,12).exp()
        loss=-torch.min(adv*ratio,adv*ratio.clamp(1-p["clip"],1+p["clip"])).mean()
        loss+=.5*(critic(x).squeeze(-1)-returns).square().mean()
        loss+=p["anchor"]*(mean[...,2:]-teacher(x)).square().sum(-1).mean()
        if not torch.isfinite(loss):
            raise FloatingPointError("Non-finite PPO loss")
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(actor.parameters(),.5,error_if_nonfinite=True)
        nn.utils.clip_grad_norm_(critic.parameters(),1.,error_if_nonfinite=True)
        opt.step()
    return float(reward.mean())


@torch.no_grad()
def evaluate(folder,lib,actor,stage,holdout=False):
    results=[]
    names=scenarios(stage)+(list(OLD) if holdout else ["reverse","turn_left","switch","wave","drum","startle_right"])
    for j,name in enumerate(names):
        for side in (-1,1) if holdout or name in ("recover","terrain") else (1,):
            seed=(9100000 if holdout else 8000000)+100*stage+2*j+int(side>0)
            e=Episode(folder,lib,name,stage,seed,side)
            scores,tilts,states,actions,twists=[],[],[],[],[]
            for _ in range(H):
                x=torch.from_numpy(e.obs())
                a=actor(x).numpy()
                r,t=e.step(a)
                scores.append(r-float((teacher(x).numpy()-a[2:])@(teacher(x).numpy()-a[2:])))
                tilts.append(t)
                states.append(e.d.qpos.copy())
                actions.append(a)
                twists.append(e.twist)
            states=np.array(states)
            delta=(e.d.qpos[:2]-e.start)*1000
            desired=e.features[:,:3]*[GAIT["speed_mm_s"],GAIT["speed_mm_s"],GAIT["yaw_rad_s"]]
            error=np.array(twists)-desired
            row=dict(skill=name,seed=seed,side=side,score=float(np.mean(scores)),fell=e.fell,
                     tilt_rms_deg=float(np.degrees(np.sqrt(np.mean(tilts)))),
                     delta_mm=delta.tolist(),height_mm=float(np.mean(states[45:110,2]-e.start_z)*1000),
                     claw_deg=float(np.degrees(states[45:110,26].mean())),
                     speed_error_mm_s=float(np.linalg.norm(error[:,:2].mean(0))),
                     yaw_error_rad_s=float(abs(error[:,2].mean())),sampled_peak_nm=e.max_torque)
            if name=="orbit":
                row.update(bearing_deg=float(np.degrees(e.bearing)),radius_error_mm=e.radial)
            if name=="recover":
                row.update(trigger=e.trigger,push_frame=e.hit,correct_side=bool(e.support==side),
                           reach_mm=float(e.reach_max),lift_mm=float(e.lift_max),
                           settled_deg=float(np.degrees(np.sqrt(np.mean(tilts[-25:])))))
            if name=="terrain":
                row.update(contact_frames=e.bar_contacts,lift_mm=float(e.lift_max),
                           passed=bool(e.d.geom(an.legs[e.leg]).xpos[0]*side>.125 and not e.bar_contacts))
            if holdout:
                np.savez_compressed(folder/f"{name}_{side}.npz",qpos=states,actions=actions,requests=e.requests,
                                    seed=seed,side=side,stage=stage,radius=e.radius)
            if name=="terrain" and not row["passed"]:
                row["score"] -= 1
            if name=="recover" and (not row["correct_side"] or e.trigger is None or
                                    not e.hit < e.trigger <= e.hit+6 or e.reach_max<3):
                row["score"] -= 1
            results.append(row)
    falls=sum(r["fell"] for r in results)
    return dict(mean=float(np.mean([r["score"] for r in results])),falls=falls,
                falls_per_minute=falls*60/(len(results)*H/an.RATE),rows=results)


def run(folder,deadline,smoke):
    folder.mkdir(parents=True,exist_ok=True)
    lock=(folder/"lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    torch.set_num_threads(1)
    torch.manual_seed(CFG["seed"])
    lib=setup(folder)
    make_bars(folder)
    actor=Actor()
    critic=nn.Sequential(nn.Linear(OBS,48),nn.Tanh(),nn.Linear(48,1))
    opt=torch.optim.Adam([*actor.parameters(),*critic.parameters()],lr=CFG["ppo"]["lr"])
    checkpoint=folder/"latest.pt"
    meta=folder/"run.json"
    epoch=0
    stage=-1
    best=None
    rejects=0
    if checkpoint.exists():
        info=json.loads(meta.read_text())
        if info["settings"]!=CFG or info["deadline"]!=deadline:
            raise ValueError("Use the original configuration and deadline to resume")
        state=torch.load(checkpoint,map_location="cpu",weights_only=True)
        actor.load_state_dict(state["actor"])
        critic.load_state_dict(state["critic"])
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        rejects=state.get("rejects",0)
        if "rejects" not in state:
            for line in (folder/"validation.jsonl").read_text().splitlines()[::-1]:
                if json.loads(line)["accepted"]:
                    break
                rejects+=1
        info.setdefault("resumes",[]).append(dict(epoch=state["epoch"],time=stamp(time.time()),
            trainer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        atomic_json(meta,info)
        epoch,stage,best=state["epoch"],state["stage"],state["best"]
    else:
        info=dict(start=time.time(),deadline=deadline,settings=CFG,drive=GAIT,randomization=RANDOMIZATION,
                  version=mj.__version__,torch=str(torch.__version__),
                  git=subprocess.check_output(["git","rev-parse","HEAD"],cwd=an.root,text=True).strip(),
                  sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          [folder/"night.xml",DRIVE/"actor.npy",*Path(__file__).parent.glob("night*.py")]})
        atomic_json(meta,info)
    start=info["start"]
    cutoff=deadline-(0 if smoke else 300)
    def persist():
        save(checkpoint,dict(actor=actor.state_dict(),critic=critic.state_dict(),optimizer=opt.state_dict(),
                           rng=torch.get_rng_state(),epoch=epoch,stage=stage,best=best,rejects=rejects))
    def status(phase):
        record=dict(phase=phase,pid=os.getpid(),start=stamp(start),updated=stamp(time.time()),end=stamp(deadline),
                    stage=stage+1,skills=scenarios(stage),environment=STAGES[stage],epoch=epoch,
                    steps=epoch*H*CFG["batch"],best=best,rejects=rejects,lr=opt.param_groups[0]["lr"])
        atomic_json(folder/"status.json",record)
        print(json.dumps(record),flush=True)
    while time.time()<cutoff:
        desired=min(len(STAGES)-1,int((time.time()-start)/(cutoff-start)*len(STAGES)))
        if smoke:
            desired=len(STAGES)-1
        changed=desired>stage
        if changed:
            if stage>=0 and (folder/f"stage-{stage+1}.pt").exists():
                actor.load_state_dict(torch.load(folder/f"stage-{stage+1}.pt",weights_only=True))
                opt.state.clear()
            for s in range(stage+1,desired+1):
                if STAGES[s]["add"]:
                    prime(actor,s)
            stage=desired
            best=None
            rejects=0
        if changed or epoch%CFG["validate_every"]==0:
            val=evaluate(folder,lib,actor,stage)
            score=val["mean"]
            accepted=val["falls"]==0 and (best is None or score>best)
            if accepted:
                rejects=0
                best=score
                save(folder/f"stage-{stage+1}.pt",actor.state_dict())
                atomic_json(folder/f"stage-{stage+1}.json",val)
            elif best is not None:
                rejects+=1
                actor.load_state_dict(torch.load(folder/f"stage-{stage+1}.pt",weights_only=True))
                opt.state.clear()
            with (folder/"validation.jsonl").open("a") as f:
                print(json.dumps(dict(stage=stage+1,epoch=epoch,score=score,falls=val["falls"],accepted=accepted,lr=opt.param_groups[0]["lr"])),file=f)
            persist()
            status("training")
        # Halve after each pair of regressions. Recover gradually after a promotion.
        target_lr=CFG["ppo"]["lr"] * (0.5**min(5,rejects//2))
        for group in opt.param_groups:
            group["lr"]=target_lr if changed else min(group["lr"]*1.004,target_lr)
        names=scenarios(stage)
        trials=[]
        for i in range(CFG["batch"]):
            seed=CFG["seed"]+epoch*CFG["batch"]+i
            name=list(OLD)[epoch%len(OLD)] if i==0 else names[(epoch+i)%len(names)]
            if i==1:
                name=names[-1]
            trials.append(Episode(folder,lib,name,stage,seed))
        update(actor,critic,opt,trials)
        epoch+=1
        if epoch%CFG["save_every"]==0:
            persist()
            status("training")
        if smoke:
            break
    if stage<0:
        raise RuntimeError("Training deadline already passed")
    persist()
    status("evaluating")
    if best is not None:
        actor.load_state_dict(torch.load(folder/f"stage-{stage+1}.pt",weights_only=True))
    else:
        raise RuntimeError("No fall-free validation candidate in final stage")
    report=evaluate(folder,lib,actor,stage,True)
    report.update(export(actor,folder))
    atomic_json(folder/"holdout.json",report)
    status("complete")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--folder",required=True,type=Path)
    parser.add_argument("--until",required=True,type=dt.datetime.fromisoformat)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    if args.until.tzinfo is None:
        parser.error("Use a timezone-aware deadline")
    run(args.folder,args.until.timestamp(),args.smoke)
