"""All training experiments + baselines on the SAME splits (data.py). Selection on VALIDATION only.

Run:  uv run --with numpy --with scikit-learn python3 -I experiments.py
Each BNN run is cached in out/runs/<name>.pkl, so re-running only re-scores. Results -> out/results.json.
"""
import json
import os
import pickle
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import bnn  # noqa: E402
import data  # noqa: E402
import policy as P  # noqa: E402

RUNS = os.path.join(HERE, "out", "runs")
S = None


def splits():
    global S
    if S is None:
        S = data.load()
    return S


# ------------------------------------------------------------------ baselines
def rulebook(X):
    """the spike's hand rulebook remapped to v2 bit numbers, plus 'near-match -> BLOCK'."""
    new_rcpt = X[:, 22] == 0
    blk = ((X[:, 4] == 1) & new_rcpt) | ((X[:, 31] == 1) & (X[:, 42] == 1)) | \
          ((X[:, 3] == 1) & (X[:, 55] == 1)) | ((X[:, 46] == 1) & (X[:, 42] == 1)) | (X[:, 56] == 1)
    rev = (X[:, 2] == 1) | ((X[:, 54] == 1) & (X[:, 48] == 1)) | (X[:, 15] == 1) | \
          (X[:, 31] == 1) | ((X[:, 8] == 0) & (X[:, 1] == 1))
    return np.where(blk, 2, np.where(rev, 1, 0))


def baselines(log):
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.tree import DecisionTreeClassifier
    sp = splits()
    Xtr, ytr, Xva, yva = sp["train"]["X"], sp["train"]["y"], sp["val"]["X"], sp["val"]["y"]
    out = {"rulebook": {"model": None, "val_acc": float((rulebook(Xva) == yva).mean()), "hp": "-"}}
    best = None
    for C in (0.01, 0.1, 1.0, 10.0):
        m = LogisticRegression(C=C, max_iter=2000).fit(Xtr, ytr)
        a = m.score(Xva, yva)
        log("  logreg C=%g val %.4f" % (C, a))
        if best is None or a > best[0]:
            best = (a, C, m)
    out["logreg"] = {"model": best[2], "val_acc": best[0], "hp": "C=%g" % best[1]}
    best = None
    for d in range(2, 17):
        m = DecisionTreeClassifier(max_depth=d, random_state=0).fit(Xtr, ytr)
        a = m.score(Xva, yva)
        if best is None or a > best[0]:
            best = (a, d, m)
    log("  tree best depth %d val %.4f" % (best[1], best[0]))
    out["tree"] = {"model": best[2], "val_acc": best[0], "hp": "depth=%d" % best[1]}
    for d in (8,):   # the treebench reference point (60k gas)
        m = DecisionTreeClassifier(max_depth=d, random_state=0).fit(Xtr, ytr)
        out["tree_d8"] = {"model": m, "val_acc": m.score(Xva, yva), "hp": "depth=8 (fixed, treebench gas point)"}
    best = None
    for hs in ((64,), (256,), (256, 256)):
        m = MLPClassifier(hidden_layer_sizes=hs, max_iter=200, early_stopping=True, random_state=0).fit(Xtr, ytr)
        a = m.score(Xva, yva)
        log("  float MLP %s val %.4f" % (hs, a))
        if best is None or a > best[0]:
            best = (a, hs, m)
    out["mlp"] = {"model": best[2], "val_acc": best[0], "hp": "hidden=%s" % (best[1],)}
    return out


# ------------------------------------------------------------------ BNN runs
def run_one(args):
    name, kw, feat = args
    path = os.path.join(RUNS, name + ".pkl")
    if os.path.exists(path):
        return name
    sp = splits()
    X = sp["train"]["X1" if feat == "v1" else "X"]
    if kw.get("teacher"):
        kw = dict(kw)
        kw.pop("teacher")
        kw["teacher_logits"] = pickle.load(open(os.path.join(RUNS, "_teacher_logits.pkl"), "rb"))
    t0 = time.time()
    layers = bnn.train(X, sp["train"]["y"], **kw)
    pickle.dump({"layers": layers, "feat": feat, "secs": time.time() - t0}, open(path, "wb"))
    return name


def configs():
    C = []
    A = dict(epochs=60, lr=0.01)                                    # (a) the spike recipe
    D = dict(epochs=150, lr=0.01, cosine=True, learn_scale=True)    # (d) improved recipe
    for s in range(3):
        C.append(("a_v1feat_s%d" % s, dict(A, seed=s), "v1"))
        C.append(("a_h64_s%d" % s, dict(A, seed=s), "v2"))
    for h in (32, 128, 256):                                        # (b) widths, recipe (a)
        for s in range(3):
            C.append(("b_h%d_s%d" % (h, s), dict(A, hidden=(h,), seed=s), "v2"))
    for h in (32, 64, 128):                                         # (b) two hidden layers
        for s in range(3):
            C.append(("b_h%dx2_s%d" % (h, s), dict(A, hidden=(h, h), seed=s), "v2"))
    for h in (32, 64, 128, 256):                                    # (d) improved, multi-seed
        for s in range(8):
            C.append(("d_h%d_s%d" % (h, s), dict(D, hidden=(h,), seed=s), "v2"))
    for h in (32, 64):
        for s in range(4):
            C.append(("d_h%dx2_s%d" % (h, s), dict(D, hidden=(h, h), seed=s), "v2"))
    for s in range(3):                                              # (d) Bop variant
        C.append(("d_bop_h64_s%d" % s, dict(D, hidden=(64,), seed=s, opt="bop", lr=0.01), "v2"))
    for h in (32, 64):                                              # (c) distillation, temperature sweep
        for T in (1, 2, 4, 8):
            for al in (0.0, 0.5):
                for s in range(3):
                    C.append(("c_h%d_T%d_a%02d_s%d" % (h, T, int(al * 10), s),
                              dict(D, hidden=(h,), seed=s, teacher=True, T=float(T), alpha=al), "v2"))
    return C


def scores_for(layers, feat, split):
    sp = splits()[split]
    return bnn.int_scores(sp["X1" if feat == "v1" else "X"], layers)


def main():
    from multiprocessing import Pool
    os.makedirs(RUNS, exist_ok=True)
    t0 = time.time()

    def log(m):
        print("[%5.0fs] %s" % (time.time() - t0, m), flush=True)

    sp = splits()
    log("baselines ...")
    base = baselines(log)
    tl = os.path.join(RUNS, "_teacher_logits.pkl")
    if not os.path.exists(tl):
        mlp = base["mlp"]["model"]
        pickle.dump(np.log(np.clip(mlp.predict_proba(sp["train"]["X"]), 1e-9, 1)), open(tl, "wb"))
    cfgs = configs()
    if os.environ.get("ONLY"):
        cfgs = [c for c in cfgs if c[0].startswith(os.environ["ONLY"])]
    log("training %d BNN runs on 8 processes ..." % len(cfgs))
    with Pool(8) as pool:
        for i, n in enumerate(pool.imap_unordered(run_one, cfgs)):
            if (i + 1) % 10 == 0:
                log("  %d/%d done (%s)" % (i + 1, len(cfgs), n))

    # ---------------- score every run on val (selection) + test + shifted (reporting only)
    yv, nv = sp["val"]["y"], sp["val"]["X"][:, P.NEAR_BIT]
    runs = {}
    for name, kw, feat in cfgs:
        r = pickle.load(open(os.path.join(RUNS, name + ".pkl"), "rb"))
        Sv = scores_for(r["layers"], feat, "val")
        runs[name] = {"layers": r["layers"], "feat": feat, "secs": r["secs"],
                      "val_acc_argmax": float((P.decide(Sv, np.zeros_like(nv), 1) == yv).mean()),
                      "neurons": bnn.n_neurons(r["layers"])}
    # ---------------- (e) ensembles from the improved width-32/64 seeds: top-k by val accuracy
    for h in (32, 64):
        pool_ = sorted([n for n in runs if n.startswith("d_h%d_s" % h)], key=lambda n: -runs[n]["val_acc_argmax"])
        for k in (2, 3):
            if len(pool_) < k:
                continue
            L = bnn.ensemble([runs[n]["layers"] for n in pool_[:k]])
            Sv = bnn.int_scores(sp["val"]["X"], L)
            runs["e_h%dx%d" % (h, k)] = {"layers": L, "feat": "v2", "secs": 0, "members": pool_[:k],
                                         "val_acc_argmax": float((P.decide(Sv, np.zeros_like(nv), 1) == yv).mean()),
                                         "neurons": bnn.n_neurons(L)}
    # ---------------- groups: pick best seed per group on VALIDATION
    groups = {}
    for n in runs:
        g = n.rsplit("_s", 1)[0] if n[0] != "e" else n
        groups.setdefault(g, []).append(n)
    res = {"groups": {}, "baselines": {}}
    for g, names in sorted(groups.items()):
        accs = [runs[n]["val_acc_argmax"] for n in names]
        best = names[int(np.argmax(accs))]
        r = runs[best]
        Sv = scores_for(r["layers"], r["feat"], "val")
        nv_ = sp["val"]["X"][:, P.NEAR_BIT]
        m, mrows = P.tune_margin(Sv, nv_, yv)
        ent = {"best_seed_run": best, "val_acc_seeds": accs, "neurons": r["neurons"], "margin": m,
               "margin_rows": mrows, "secs": r["secs"]}
        for split in ("val", "test", "shifted"):
            Ss = scores_for(r["layers"], r["feat"], split)
            y = sp[split]["y"]
            nr = sp[split]["X"][:, P.NEAR_BIT]
            ent[split] = P.metrics(y, P.decide(Ss, nr, m))
            ent[split + "_argmax"] = P.metrics(y, P.decide(Ss, np.zeros_like(nr), 1))
        res["groups"][g] = ent
        pickle.dump(r["layers"], open(os.path.join(RUNS, "_best_%s.pkl" % g), "wb"))
        log("%-18s n=%3d  val %.4f (seeds %s)  m=%d  val cost %.4f  test %.4f  shifted %.4f" % (
            g, r["neurons"], ent["val"]["acc"], " ".join("%.3f" % a for a in accs), m, ent["val"]["cost"],
            ent["test"]["acc"], ent["shifted"]["acc"]))
    for b, v in base.items():
        ent = {"hp": v["hp"], "val_acc": v["val_acc"]}
        for split in ("val", "test", "shifted"):
            X, y = sp[split]["X"], sp[split]["y"]
            p = rulebook(X) if v["model"] is None else v["model"].predict(X)
            ent[split] = P.metrics(y, P.force_near(p, X[:, P.NEAR_BIT]))
            ent[split + "_scen"] = P.per_scenario(y, P.force_near(p, X[:, P.NEAR_BIT]), sp[split]["scen"])
        res["baselines"][b] = ent
        log("baseline %-9s %-30s val %.4f test %.4f shifted %.4f" % (b, v["hp"], ent["val"]["acc"],
                                                                    ent["test"]["acc"], ent["shifted"]["acc"]))
    json.dump(res, open(os.path.join(HERE, "out", "results.json"), "w"), indent=1)
    log("wrote out/results.json")


if __name__ == "__main__":
    main()
