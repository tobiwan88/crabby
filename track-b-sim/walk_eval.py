"""Export INT8 weights, verify C parity and run paired trials with unseen disturbances."""
import ctypes as ct
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from joy_export import ORDER, SRC, array
from walk import CFG, DIR, MIX, N, OUT, Trial, an


def export(w, refs, gains):
    scales = np.maximum(abs(w).max(axis=1), 1e-8)/127
    quant = np.rint(w/scales[:, None]).astype(np.int8)
    score = np.rint(np.stack([refs[k][:, 7:][:, ORDER] for k in DIR])*10000)
    assert np.abs(score).max() < 32768 and an.RATE == 50
    header = (f"#define WALK_N {N}\n" + array("policy", quant, "int8_t") + array("scale", scales)
              + array("imu_gain", np.array(gains)) + array("directions", np.array(list(DIR.values()))) + array("mix", MIX)
              + array("hip_scale", np.array(CFG["hip_scale_rad"])) + array("gait", score, "int16_t"))
    (SRC / "walk_data.h").write_text(header)
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp)/"walk.so"
        cmd = ["cc", "-Wall", "-Wextra", "-Werror", "-std=c11", "-O2", "-shared", "-fPIC",
               str(SRC / "walk.c"), "-o", str(lib), "-lm"]
        build = subprocess.run(cmd, capture_output=True)
        if build.returncode:
            sdks = sorted(Path("/Library/Developer/CommandLineTools/SDKs").glob("MacOSX2[0-6]*.sdk"))
            if not sdks or b"tapi error" not in build.stderr:
                raise RuntimeError(build.stderr.decode())
            subprocess.run([*cmd, "-isysroot", str(sdks[-1])], check=True)
        fn = ct.CDLL(str(lib)).walk_frame
    ptr = ct.POINTER(ct.c_float)
    fn.argtypes, fn.restype = [ptr, ct.c_int, ct.c_size_t, ptr, ptr], ct.c_bool
    guard = (ct.c_float*22)(*([1]*22))
    state, imu = (ct.c_float*2)(), (ct.c_float*6)()
    assert not fn(state, 4, 0, imu, guard)
    imu[0] = np.nan
    assert not fn(state, 0, 0, imu, guard) and all(v == 1 for v in guard)
    assert not fn(None, 0, 0, imu, guard)
    return fn


def test():
    w = np.load(OUT / "actor.npy")
    refs = dict(np.load(OUT / "refs.npz"))
    gains = json.loads((OUT/"gains.json").read_text())["selected"]
    fn = export(w, refs, gains)
    max_err = 0
    runs = []
    for seed in range(7000, 7012):
        for index, name in enumerate(DIR):
            for mode in ("base", "no_imu", "imu"):
                t = Trial(refs, name, seed, cycles=2)
                state, out = (ct.c_float*2)(), (ct.c_float*22)()
                tilts, states, sensors = [], [], []
                peak = 0
                for i in range(2*N):
                    sample = t.sensor+t.noise[i] if mode=="imu" else np.array([0, 0, 9.81, 0, 0, 0])
                    sensors.append(sample)
                    if mode == "base":
                        command = t.ref[i%N, 7:]
                    else:
                        if not fn(state, index, i, (ct.c_float*6)(*sample), out):
                            raise RuntimeError("C inference rejected sample")
                        command = np.array(out)[np.argsort(ORDER)]
                        if mode == "imu":
                            expected = t.ref[i%N, 7:].copy()
                            x = t.obs()
                            x[4:] *= gains[index]
                            expected[1:18:3] += CFG["hip_scale_rad"]*(MIX @ np.tanh(w @ x))
                            max_err = max(max_err, np.abs(expected-command).max())
                    _, tilt = t.step(np.zeros(2), command)
                    peak = max(peak, abs(t.d.actuator_force).max())
                    tilts.append(tilt)
                    states.append(t.d.qpos.copy())
                delta = (t.d.qpos[:2]-t.start)*1000
                runs.append(dict(seed=seed, direction=name, mode=mode, fell=t.fell,
                                 speed_mm_s=float(delta @ t.vec/(2*CFG["cycle_s"])),
                                 cross_mm=float(abs(delta @ np.array([-t.vec[1], t.vec[0]]))),
                                 tilt_deg=float(np.degrees(np.sqrt(np.mean(tilts)))), sampled_peak_Nm=float(peak)))
                if seed == 7000 and mode == "imu":
                    np.savez(OUT/f"{name}.npz", qpos=states, imu=sensors)
    assert np.degrees(max_err)<.1
    summary = {}
    for mode in ("base", "no_imu", "imu"):
        rows = [r for r in runs if r["mode"]==mode]
        summary[mode] = {k:float(np.mean([r[k] for r in rows])) for k in ("speed_mm_s", "cross_mm", "tilt_deg")}
        summary[mode]["falls"] = sum(r["fell"] for r in rows)
    print(summary, np.degrees(max_err))
    (OUT/"evaluation.json").write_text(json.dumps(dict(summary=summary, max_deg=float(np.degrees(max_err)), runs=runs), indent=2))


if __name__ == "__main__":
    test()
