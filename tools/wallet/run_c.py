"""Retrain ONLY c_h64_T1_a05 on the fixed generator, same procedure as experiments.py.
Run: uv run --with numpy --with scikit-learn python3 -I run_c.py"""
import json, os, pickle, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import experiments as E, bnn, data, policy as P, gen_data
from sklearn.neural_network import MLPClassifier

t0 = time.time()
def log(m): print("[%4.0fs] %s" % (time.time() - t0, m), flush=True)
sp = E.splits()
log("splits built; validator %s" % gen_data.CHECKED)
os.makedirs(E.RUNS, exist_ok=True)
Xtr, ytr, Xva, yva = sp["train"]["X"], sp["train"]["y"], sp["val"]["X"], sp["val"]["y"]
best = None
for hs in ((64,), (256,), (256, 256)):          # teacher: same selection as baselines()
    m = MLPClassifier(hidden_layer_sizes=hs, max_iter=200, early_stopping=True, random_state=0).fit(Xtr, ytr)
    a = m.score(Xva, yva); log("float MLP %s val %.4f" % (hs, a))
    if best is None or a > best[0]: best = (a, hs, m)
pickle.dump(np.log(np.clip(best[2].predict_proba(Xtr), 1e-9, 1)), open(os.path.join(E.RUNS, "_teacher_logits.pkl"), "wb"))
D = dict(epochs=150, lr=0.01, cosine=True, learn_scale=True)
names = []
for s in range(3):
    n = "c_h64_T1_a05_s%d" % s
    E.run_one((n, dict(D, hidden=(64,), seed=s, teacher=True, T=1.0, alpha=0.5), "v2")); names.append(n); log("trained " + n)
yv, nv = yva, sp["val"]["X"][:, P.NEAR_BIT]
accs, runs = [], []
for n in names:
    r = pickle.load(open(os.path.join(E.RUNS, n + ".pkl"), "rb")); runs.append(r)
    accs.append(float((P.decide(bnn.int_scores(sp["val"]["X"], r["layers"]), np.zeros_like(nv), 1) == yv).mean()))
b = int(np.argmax(accs)); layers = runs[b]["layers"]
Sv = bnn.int_scores(sp["val"]["X"], layers)
m, rows = P.tune_margin(Sv, nv, yv)
ent = {"best_seed_run": names[b], "val_acc_seeds": accs, "margin": m, "margin_rows": rows}
for split in ("val", "test", "shifted"):
    Ss = bnn.int_scores(sp[split]["X"], layers); y = sp[split]["y"]
    ent[split] = P.metrics(y, P.decide(Ss, sp[split]["X"][:, P.NEAR_BIT], m))
    cf = np.array(ent[split]["confusion"]); ent[split]["pred_review_rate"] = float(cf[:, 1].sum() / cf.sum())
pickle.dump(layers, open(os.path.join(E.RUNS, "_best_c_h64_T1_a05.pkl"), "wb"))
json.dump({"groups": {"c_h64_T1_a05": ent}}, open(os.path.join(HERE, "out", "results.json"), "w"), indent=1)
log("seed accs %s best %s margin %d" % (accs, names[b], m))
for k in ("val", "test", "shifted"):
    e = ent[k]; log("%s acc %.4f review_pred %.4f drain_allowed %d cost %.4f" % (k, e["acc"], e["pred_review_rate"], e["drain_allowed"], e["cost"]))
