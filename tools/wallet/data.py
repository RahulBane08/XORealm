"""Build and cache the four splits. All from DIFFERENT generator seeds.

  train   40000  Gen(101)                         profiles retail/dao/trader
  val     10000  Gen(202)                         same distribution; ALL hyperparameters are chosen here
  test    10000  Gen(303)                         same distribution; touched only for final reporting
  shifted 10000  5000 Gen(404, shift=True)  (param shift on the training profiles)
                 5000 Gen(505, HELDOUT profiles treasury/merchant, unshifted params)
"""
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import features as F  # noqa: E402
import features_v1 as F1  # noqa: E402
from gen_data import Gen, HELDOUT_PROFILES  # noqa: E402

CACHE = os.path.join(HERE, "out", "splits.pkl")


def build():
    ds = {
        "train": Gen(101).dataset(40000),
        "val": Gen(202).dataset(10000),
        "test": Gen(303).dataset(10000),
        "shifted": Gen(404, shift=True).dataset(5000) + Gen(505, profiles=HELDOUT_PROFILES).dataset(5000),
    }
    for i, e in enumerate(ds["shifted"]):
        e["shift_kind"] = "params" if i < 5000 else "profiles"
    out = {}
    for k, d in ds.items():
        X = np.array([F.extract_ex(e) for e in d], dtype=np.int8)
        X1 = np.array([F1.extract(e["hist"], e["created_h"], e["A"], e["to"], e["B"], e["now_h"], e["now_t"])
                       for e in d], dtype=np.int8)
        y = np.array([e["label"] for e in d])
        out[k] = {"X": X, "X1": X1, "y": y, "scen": np.array([e["scen"] for e in d]),
                  "prof": np.array([e["prof"] for e in d]),
                  "kind": np.array([e.get("shift_kind", "-") for e in d]), "raw": d}
    return out


def load():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    out = build()
    pickle.dump(out, open(CACHE, "wb"))
    return out


if __name__ == "__main__":
    import time
    t0 = time.time()
    S = load()
    print("built in %.1fs" % (time.time() - t0))
    for k, v in S.items():
        X, y = v["X"], v["y"]
        print(k, len(y), np.bincount(y).tolist(), "never-fire bits:", [i for i in range(64) if X[:, i].sum() == 0])
    Xtr, ytr = S["train"]["X"], S["train"]["y"]
    for b in range(56, 64):
        print("bit %d rate by class (train): %s" % (b, [round(float(Xtr[ytr == c, b].mean()), 3) for c in range(3)]))
    # duplicate-input leak check: fraction of test bit-vectors that also appear in train
    tr = set(map(bytes, S["train"]["X"]))
    for k in ("val", "test", "shifted"):
        print("%s: %.3f of bit-vectors also occur in train" % (k, np.mean([bytes(x) in tr for x in S[k]["X"]])))
