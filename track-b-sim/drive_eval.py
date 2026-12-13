"""Paired evaluations of the deployed C actor, with and without IMU observations."""
import json
import numpy as np
from drive import CFG, DRUM, Drive, F, INV, MIX, OUT, STARTLE, State, WAVE, compile_c


def sequence(*segments):
    return np.vstack([np.tile([x,y,w,g],(n,1)) for n,x,y,w,g in segments])


def repertoire():
    clips = {}
    for side, sign in (("left",1),("right",-1)):
        clips["turn_"+side] = sequence((175,0,0,.30*sign,0),(25,0,0,0,0))
        clips["sprint_"+side] = sequence((30,12*sign,0,0,0),(115,42*sign,0,0,0),
                                        (25,18*sign,0,0,0),(30,0,0,0,0))
        clips["startle_"+side] = sequence((15,0,0,0,0),(135,sign,0,0,STARTLE),(50,0,0,0,0))
    clips.update(drum=sequence((200,0,0,0,DRUM)), wave=sequence((200,0,0,0,WAVE)),
                 stabilize=sequence((175,0,-22,0,0),(25,0,0,0,0)),
                 reverse=sequence((65,0,-15,0,0),(60,0,-32,0,0),(100,0,24,0,0),(25,0,0,0,0)),
                 switch=sequence((95,28,0,0,0),(125,-28,0,0,0),(30,0,0,0,0)),
                 curve=sequence((110,0,-18,.16,0),(110,0,-18,-.16,0),(30,0,0,0,0)))
    return clips


def check(lib):
    state, out, imu, req = State(), (F*22)(*([1]*22)), (F*6)(), (F*3)()
    assert not lib.drive_frame(state,req,4,imu,out)
    assert not lib.drive_frame(None,req,0,imu,out)
    imu[0] = np.nan
    assert not lib.drive_frame(state,req,0,imu,out)
    imu[0],req[1] = 0,np.inf
    assert not lib.drive_frame(state,req,0,imu,out)
    assert all(v==1 for v in out) and state.age == 0


def run(lib, w, name, requests, seed, height, mode, save=False):
    trial = Drive(lib,requests,seed,height)
    state, slots = State(), (F*22)()
    poses, twists, tilts, outputs = [], [], [], []
    error = peak = 0.
    for i,(x,y,yaw,g) in enumerate(requests):
        sample = trial.sensor+trial.noise[i] if mode=="imu" else [0,0,9.81,0,0,0]
        if not lib.drive_frame(state,(F*3)(x,y,yaw),int(g),(F*6)(*sample),slots):
            raise RuntimeError((name,i))
        command = np.array(slots)[INV]
        if mode=="base":
            command = trial.commands[i]
        if mode=="imu":
            expected = trial.commands[i].copy()
            expected[1:18:3] += CFG["hip_scale_rad"]*(MIX @ np.tanh(w @ trial.obs()))
            error = max(error, float(abs(command-expected).max()))
        _, tilt = trial.step(np.zeros(2),command)
        poses.append(trial.d.qpos.copy())
        outputs.append(command)
        twists.append(trial.twist)
        tilts.append(tilt)
        peak = max(peak,float(abs(trial.d.actuator_force).max()))
    poses, twists = np.array(poses),np.array(twists)
    if save:
        np.savez_compressed(OUT/f"{name}.npz", qpos=poses, twist=twists, commands=outputs,
                            requests=requests, seed=seed, height=height)
    delta = (poses[-1,:2]-trial.start)*1000
    return dict(name=name, seed=seed, height=height, mode=mode, fell=trial.fell,
                tilt_deg=float(np.degrees(np.sqrt(np.mean(tilts)))), x_mm=float(delta[0]), y_mm=float(delta[1]),
                yaw_deg=float(np.degrees(np.arctan2(trial.d.xmat[1,3],trial.d.xmat[1,0]))),
                dip_mm=float(1000*(trial.start_z-poses[:,2].min())), sampled_peak_nm=peak,
                parity_deg=float(np.degrees(error)), speed_deg_s=float(np.degrees(abs(np.diff(outputs,axis=0)).max())*50),
                speeds=[np.mean(twists[a:b],axis=0).tolist() for a,b in
                        {"reverse":[(25,65),(90,125),(175,225)],"switch":[(25,95),(150,220)],
                         "curve":[(35,110),(145,220)]}.get(name,[(55,145)])])


def main():
    w = np.load(OUT/"actor.npy")
    lib = compile_c(w)
    check(lib)
    runs = []
    for name, requests in repertoire().items():
        for seed in range(8400,8406):
            height = [0,1.5,3][seed%3]
            for mode in ("base","fixed","imu"):
                runs.append(run(lib,w,name,requests,seed,height,mode,seed==8402 and mode=="imu"))
        print(name, runs[-1],flush=True)
    (OUT/"evaluation.json").write_text(json.dumps(runs,indent=2))
    assert max(r["parity_deg"] for r in runs)<.1
    assert not any(r["fell"] for r in runs if r["mode"]=="imu")


if __name__ == "__main__":
    main()
