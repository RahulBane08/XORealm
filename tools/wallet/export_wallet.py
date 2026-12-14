"""Export the retrained c_h64_T1_a05 to models/wallet/wallet-v2.gm1 + golden.json (1000 test + 300 shifted).
Run: uv run --with numpy python3 -I export_wallet.py"""
import hashlib, json, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bnn, data, features as F, gm1_ref, policy as P
from export import to_gm1
name = "c_h64_T1_a05"
margin = json.load(open(os.path.join(HERE, "out", "results.json")))["groups"][name]["margin"]
sp = data.load()
layers = pickle.load(open(os.path.join(HERE, "out", "runs", "_best_%s.pkl" % name), "rb"))
model = to_gm1(layers)
for split in ("test", "shifted"):
    X = sp[split]["X"]; S = bnn.int_scores(X, layers); mism = 0
    for i in range(len(X)):
        r = gm1_ref.evaluate(model, F.pack(X[i].tolist()))
        mism += r["scores"] != S[i].tolist() or r["argmax"] != int(np.argmax(S[i]))
    print(split, "python GM1 vs numpy mismatches:", mism); assert mism == 0
rng = np.random.default_rng(15); vecs = []
for split, k in (("test", 1000), ("shifted", 300)):
    X = sp[split]["X"]
    for i in rng.choice(len(X), k, replace=False):
        inp = F.pack(X[i].tolist()); r = gm1_ref.evaluate(model, inp)
        dec = int(P.decide(np.array([r["scores"]]), np.array([X[i, P.NEAR_BIT]]), margin)[0])
        vecs.append({"in": inp.hex(), "scores": r["scores"], "argmax": r["argmax"], "decision": dec})
dst = os.path.abspath(os.path.join(HERE, "..", "..", "models", "wallet"))
open(os.path.join(dst, "wallet-v2.gm1"), "wb").write(model)
json.dump({"model": name, "margin": margin, "vectors": vecs}, open(os.path.join(dst, "golden.json"), "w"))
print(len(model), hashlib.sha256(model).hexdigest(), len(vecs), margin)
