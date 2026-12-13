"""Re-run the selected policy with host C inference on the final holdout seeds."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import torch

from drive import F, PTR, SRC, compile_c
from night_env import Episode, H, OBS, ACT
from night_model import Actor, atomic_json
from night_train import evaluate


def verify(folder):
    stage=json.loads((folder/"status.json").read_text())["stage"]
    actor=Actor()
    actor.load_state_dict(torch.load(folder/f"stage-{stage}.pt",weights_only=True))
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"policy.so"
        cmd=["cc","-Wall","-Wextra","-Werror","-std=c11","-O2","-shared","-fPIC",
             "-I",str(folder),str(SRC/"night_actor.c"),"-o",str(path),"-lm"]
        build=subprocess.run(cmd,capture_output=True)
        if build.returncode:
            sdks=sorted(Path("/Library/Developer/CommandLineTools/SDKs").glob("MacOSX2[0-6]*.sdk"))
            if not sdks or b"tapi error" not in build.stderr:
                raise RuntimeError(build.stderr.decode())
            subprocess.run([*cmd,"-isysroot",str(sdks[-1])],check=True)
        fn=ct.CDLL(str(path)).night_actor
    fn.argtypes,fn.restype=[PTR,PTR],ct.c_bool
    guard=(F*ACT)(*([1]*ACT))
    assert not fn(None,guard) and not fn((F*OBS)(np.nan),guard) and all(v==1 for v in guard)
    class Runner:
        error=0.
        frames=0
        def __call__(self,x):
            y=torch.empty(ACT)
            if not fn(x.numpy().ctypes.data_as(PTR),y.numpy().ctypes.data_as(PTR)):
                raise RuntimeError("INT8 inference rejected observation")
            self.error=max(self.error,float((actor(x)-y).abs().max()))
            self.frames+=1
            return y
    runner=Runner()
    # Evaluation writes replays into the supplied folder, so isolate them from FP32.
    dst=folder/"int8"
    dst.mkdir(exist_ok=True)
    for p in folder.glob("*.xml"):
        (dst/p.name).write_bytes(p.read_bytes())
    report=evaluate(dst,compile_c(),runner,stage-1,True)
    report.update(frames=runner.frames,max_action_error=runner.error)
    atomic_json(folder/"int8.json",report)
    print(report["frames"],report["falls"],report["max_action_error"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    verify(parser.parse_args().folder)
