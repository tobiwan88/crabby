"""Select direction-specific IMU gain using validation disturbances only."""
import json

import numpy as np

from walk import DIR, N, OUT, Trial


def tune():
    w = np.load(OUT / "actor.npy")
    refs = dict(np.load(OUT / "refs.npz"))
    gains = [0, .5, 1, 1.5, 2]
    scores, chosen = {}, []
    for name in DIR:
        scores[name] = []
        for gain in gains:
            rewards = []
            for seed in range(3101, 3107):
                t = Trial(refs, name, seed, cycles=2)
                for _ in range(2*N):
                    x = t.obs()
                    x[4:] *= gain
                    rewards.append(t.step(np.tanh(w @ x))[0])
            scores[name].append(float(np.mean(rewards)))
        chosen.append(gains[np.argmax(scores[name])])
        print(name, scores[name], chosen[-1], flush=True)
    (OUT / "gains.json").write_text(json.dumps(dict(gains=gains, scores=scores, selected=chosen), indent=2))


if __name__ == "__main__":
    tune()
