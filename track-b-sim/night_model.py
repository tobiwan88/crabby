"""One shared actor. The earlier drive actor initializes the linear skip connection."""
import os
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from night_env import OBS, ACT, DRIVE, CFG


class Actor(nn.Module):
    def __init__(self):
        super().__init__()
        self.skip = nn.Linear(OBS, ACT, bias=False)
        self.hidden = nn.Linear(OBS, CFG["hidden"])
        self.out = nn.Linear(CFG["hidden"],ACT)
        with torch.no_grad():
            self.skip.weight.zero_()
            self.skip.weight[:2,:9].copy_(torch.from_numpy(np.load(DRIVE/"actor.npy")))
            self.out.weight.zero_()
            self.out.bias.zero_()

    def forward(self,x):
        return torch.tanh(self.skip(x)+self.out(torch.tanh(self.hidden(x))))


def teacher(x):
    # Demonstrations in normalized action space. Stabilization is optimized by PPO.
    sneak,sleep,threat,peek = x[...,9:13].unbind(-1)
    lift,reach = x[...,18:].unbind(-1)
    return torch.stack([(sneak*.62+sleep*.86-threat*.60),
                        peek*.77, (.38*sleep-.72*threat-.26*peek.abs()),
                        (-.61*sleep+.53*threat), .84*lift, .88*reach],dim=-1)


def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    os.replace(tmp,path)


def save(path, data):
    tmp = path.with_suffix(".tmp")
    torch.save(data,tmp)
    os.replace(tmp,path)


def export(actor, folder):
    """Portable ONNX and the same dense layers as int8 C arrays for the S3."""
    import onnx
    from onnx import helper as h, TensorProto as T, numpy_helper
    import onnxruntime as rt
    from joy_export import array
    folder.mkdir(exist_ok=True,parents=True)
    nodes, initializers, c = [], [], ["#pragma once\n#include <stdint.h>\n"]
    layers = {}
    for name in ("skip","hidden","out"):
        layer = getattr(actor,name)
        weight = layer.weight.detach().numpy()
        bias = layer.bias.detach().numpy() if layer.bias is not None else np.zeros(ACT,dtype=np.float32)
        scale = np.maximum(np.max(abs(weight),axis=1),1e-8)/127
        quant = np.rint(weight/scale[:,None]).astype(np.int8)
        layers[name] = (quant*scale[:,None],bias)
        c.extend([array("night_"+name,quant,"int8_t"),array("night_"+name+"_scale",scale),
                  array("night_"+name+"_bias",bias)])
        initializers.extend([numpy_helper.from_array(weight,name+"_w"),numpy_helper.from_array(bias,name+"_b")])
        nodes.append(h.make_node("Gemm",["x" if name!="out" else "activated",name+"_w",name+"_b"],[name],transB=1))
        if name=="hidden":
            nodes.append(h.make_node("Tanh",["hidden"],["activated"]))
    nodes.extend([h.make_node("Add",["skip","out"],["sum"]),h.make_node("Tanh",["sum"],["actions"])])
    graph=h.make_graph(nodes,"CrabbyNight",[h.make_tensor_value_info("x",T.FLOAT,[None,OBS])],
                       [h.make_tensor_value_info("actions",T.FLOAT,[None,ACT])],initializers)
    model=h.make_model(graph,opset_imports=[h.make_opsetid("",13)],ir_version=8)
    onnx.checker.check_model(model)
    raw=model.SerializeToString()
    assert len(raw)<=CFG["onnx_limit_bytes"]
    session=rt.InferenceSession(raw,providers=["CPUExecutionProvider"])
    x=np.random.default_rng(411).uniform(-1,1,(128,OBS)).astype(np.float32)
    y=actor(torch.from_numpy(x)).detach().numpy()
    np.testing.assert_allclose(session.run(None,{"x":x})[0],y,atol=2e-6)
    def dense(k,v):
        w,b=layers[k]
        return v@w.T+b
    i8=np.tanh(dense("skip",x)+dense("out",np.tanh(dense("hidden",x))))
    for name,data in (("actor.onnx",raw),("night_weights.h","".join(c).encode())):
        tmp=folder/(name+".tmp")
        tmp.write_bytes(data)
        os.replace(tmp,folder/name)
    return {"onnx_bytes":len(raw),"int8_max_action_delta_random":float(np.max(abs(y-i8)))}
