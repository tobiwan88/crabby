"""Export the CAD-trained residual and choreography, then replay the actual C outputs."""
import ctypes as ct
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from joy_learn import features
from joy_sim import OUT, an, model, rollout

SRC = an.root / "track-c-hw-fw/joy-s3/main"
# Firmware slot -> simulation joint. Check against map_angles on every frame.
ORDER = np.array([3*i+j for i in range(6) for j in (0, 1)] + list(range(18, 22)) + list(range(2, 18, 3)))


def array(name, values, dtype="float"):
    def fmt(x):
        if np.ndim(x):
            return "{" + ",\n".join(map(fmt, x)) + "}"
        return f"{x:.9e}f" if dtype == "float" else str(int(x))
    shape = "".join(f"[{n}]" for n in values.shape)
    return f"static const {dtype} {name}{shape} = {fmt(values)};\n"


def run_c():
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "joy.so"
        cmd = ["cc", "-Wall", "-Wextra", "-Werror", "-std=c11", "-O2", "-shared",
                        "-fPIC", str(SRC / "joy.c"), "-o", str(lib)]
        build = subprocess.run(cmd, capture_output=True)
        if build.returncode:
            sdks = sorted(Path("/Library/Developer/CommandLineTools/SDKs").glob("MacOSX2[0-6]*.sdk"))
            if not sdks or b"tapi error" not in build.stderr:
                raise RuntimeError(build.stderr.decode())
            subprocess.run([*cmd, "-isysroot", str(sdks[-1])], check=True)
        fn = ct.CDLL(str(lib)).joy_frame
        ptr = ct.POINTER(ct.c_float)
        fn.argtypes, fn.restype = [ct.c_size_t, ptr], ct.c_bool
        output = np.empty((1200, 22), dtype=np.float32)
        for i, row in enumerate(output):
            if not fn(i, row.ctypes.data_as(ptr)):
                raise RuntimeError(i)
        guard = np.ones(22, dtype=np.float32)
        assert not fn(1200, guard.ctypes.data_as(ptr)) and np.all(guard == 1)
        assert not fn(0, None)
        return output[:, np.argsort(ORDER)]


def main():
    data = np.load(OUT / "target.npz")
    ref = data["qpos"]
    np.testing.assert_allclose(ref[:, 7:][:, ORDER], data["channels"])
    w = np.load(OUT / "residual.npz")["weights"]
    matrix = w[1:].T[ORDER][:, np.r_[ORDER, ORDER+22]]
    columns = np.maximum(abs(matrix).max(axis=0), 1e-8)
    rows = np.maximum(abs(matrix/columns).max(axis=1), 1e-8)/127
    quant = np.rint(matrix/columns/rows[:, None]).astype(np.int8)
    score = np.rint(data["channels"]*10000)
    assert np.abs(score).max() < 32768
    # Lower gain and a static hip trim selected on beats 1–32 to limit base drift.
    gain = .25
    trim = np.zeros(22)
    trim[1:18:3] = np.radians(-1)
    header = (array("score", score, "int16_t") + array("weights", quant, "int8_t")
              + array("row_scale", rows) + array("input_scale", columns) + array("bias", w[0, ORDER])
              + array("trim", trim[ORDER]) + array("gain", np.array(gain)))
    (SRC / "joy_data.h").write_text(header)
    actual = run_c()
    expected = ref[:, 7:] + gain*np.clip(features(ref) @ w, -.12, .12) + trim
    diff = np.degrees(np.abs(actual - expected))
    assert diff.max() < .1, diff.max()
    cmd = ref.copy()
    cmd[:, 7:] = actual
    states, swing, peak = rollout(model(), cmd, 0)
    np.savez_compressed(OUT / "esp32.npz", qpos=states, swing=swing, ctrl=actual)
    e = states[960:]-ref[960:]
    report = dict(frames=len(ref), weight_bytes=quant.nbytes, score_bytes=score.size*2,
                  max_vs_float_deg=float(diff.max()), peak_Nm=peak, gain=gain, hip_trim_deg=-1,
                  test_joint_rms_deg=float(np.degrees(np.mean(e[:, 7:]**2)**.5)),
                  test_body_rms_mm=float(1000*np.mean(np.sum(e[:, :3]**2, axis=1))**.5))
    print(report)
    (OUT / "esp32.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
