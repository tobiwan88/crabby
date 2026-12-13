"""Fit a feed-forward residual from tracking errors on the first 32 beats only."""
import json

import numpy as np

from joy_sim import OUT, model, rollout


def features(ref):
    q = ref[:, 7:]
    # The next target is available at playback time. No measured state required.
    return np.column_stack((np.ones(len(q)), q, np.diff(q, axis=0, append=q[-1:]) * 10))


def train(m, ref):
    x = features(ref)
    weights = np.zeros((x.shape[1], 22))
    for _ in range(3):
        cmd = ref.copy()
        cmd[:, 7:] += np.clip(x @ weights, -.12, .12)
        actual, _, _ = rollout(m, cmd, 0)
        error = ref[:, 7:] - actual[:, 7:]
        weights += 0.6 * np.linalg.solve(x.T @ x + .2*np.eye(x.shape[1]), x.T @ error)
    return weights


if __name__ == "__main__":
    ref = np.load(OUT / "target.npz")["qpos"]
    split = len(ref)*4//5
    m = model()
    weights = train(m, ref[:split])
    np.savez(OUT / "residual.npz", weights=weights, split=split, limit_rad=.12)
    cmd = ref.copy()
    cmd[:, 7:] += np.clip(features(ref) @ weights, -.12, .12)
    states, swing, peak = rollout(m, cmd, 0)
    np.savez_compressed(OUT / "learned.npz", qpos=states, swing=swing, ctrl=cmd[:, 7:])
    scores = {}
    for name in ("sim0", "sim-2", "learned"):
        err = np.load(OUT / f"{name}.npz")["qpos"][split:] - ref[split:]
        scores[name] = dict(joint_rms_deg=float(np.degrees(np.sqrt(np.mean(err[:, 7:]**2)))),
                            body_rms_mm=float(1000*np.sqrt(np.mean(np.sum(err[:, :3]**2, axis=1)))))
    print(scores)
    (OUT / "test.json").write_text(json.dumps(dict(final_eight_beats=scores, learned_peak_Nm=peak), indent=2))
