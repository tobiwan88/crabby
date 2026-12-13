"""CPU PPO on top of fixed tripod references. Only the small actor goes to C."""
import hashlib
import json
import subprocess

import numpy as np
import torch
from torch import nn

from walk import CFG, DIR, N, OUT, Trial, setup, an


def train(drive=False):
    if drive:
        import drive as unified
        cfg, out, horizon, inputs = unified.CFG, unified.OUT, unified.CFG["horizon"], 9
        lib = unified.setup()
        def trial(seed, i):
            return unified.random_trial(lib, seed)
        model = out/"drive.xml"
    else:
        cfg, out, horizon, inputs = CFG, OUT, N, 8
        refs = setup()
        def trial(seed, i):
            return Trial(refs, list(DIR)[i%4], seed)
        model = out/"walk.xml"
    seed, batch, p = cfg["seed"], cfg["batch"], cfg["ppo"]
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    actor = nn.Sequential(nn.Linear(inputs, 2, bias=False), nn.Tanh())
    nn.init.zeros_(actor[0].weight)
    critic = nn.Sequential(nn.Linear(inputs, 32), nn.Tanh(), nn.Linear(32, 1))
    optimizer = torch.optim.Adam([*actor.parameters(), *critic.parameters()], lr=p["lr"])
    std = cfg["noise_std"]
    best, history = -np.inf, []
    for epoch in range(cfg["epochs"]):
        trials = [trial(seed+epoch*batch+i, i) for i in range(batch)]
        samples = []
        with torch.no_grad():
            for _ in range(horizon):
                x = torch.from_numpy(np.stack([t.obs() for t in trials]))
                mu = actor(x)
                a = mu + std*torch.randn_like(mu)
                r = torch.tensor([t.step(u)[0] for t, u in zip(trials, a.numpy())], dtype=torch.float32)
                samples.append((x, mu, a, r, critic(x).squeeze(1)))
            x, old, a, reward, v = map(torch.stack, zip(*samples))
            adv = torch.zeros_like(v)
            gae = next_v = 0
            for i in reversed(range(horizon)):
                gae = reward[i] + p["gamma"]*next_v-v[i] + p["gamma"]*p["lambda"]*gae
                adv[i], next_v = gae, v[i]
            returns = adv + v
            adv = (adv-adv.mean())/(adv.std()+1e-6)
        for _ in range(p["updates"]):
            ratio = (((a-old)**2-(a-actor(x))**2).sum(-1)/(2*std**2)).exp()
            loss = -torch.min(adv*ratio, adv*ratio.clamp(1-p["clip"], 1+p["clip"])).mean()
            loss += .5*(critic(x).squeeze(-1)-returns).square().mean()
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(actor.parameters(), .5)
            optimizer.step()
        w = actor[0].weight.detach().numpy().copy()
        validation = [trial(3100+i if drive else 3100, i) for i in range(4)]
        score = np.mean([t.step(np.tanh(w @ t.obs()))[0] for t in validation for _ in range(horizon)])
        if score > best:
            best = score
            np.save(out / "actor.npy", w)
        history.append(float(score))
        print(epoch+1, round(score, 4), round(best, 4), flush=True)
    report = dict(config=cfg, simulation=CFG, steps=horizon*batch*cfg["epochs"], validation=history,
                  git=subprocess.check_output(["git","rev-parse","HEAD"], cwd=an.root, text=True).strip(),
                  model_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                  torch=torch.__version__)
    (out / "training.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--drive", action="store_true")
    train(parser.parse_args().drive)
