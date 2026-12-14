"""Export a trained group (out/runs/_best_<group>.pkl) to GM1, prove Python reference == numpy, write Gno
goldens + feature-parity cases, and build one gas-probe package per requested size.

Run:  uv run --with numpy python3 -I export.py <deploy_group> [<gas_group> ...]
"""
import hashlib
import json
import os
import pickle
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import bnn  # noqa: E402
import data  # noqa: E402
import features as F  # noqa: E402
import gm1_ref  # noqa: E402
import policy as P  # noqa: E402
from gen_data import ring_totals  # noqa: E402

OUT = os.path.join(HERE, "out")
GNO = os.path.join(HERE, "gno", "walletguard")
GAS = os.path.join(OUT, "gas")


def to_gm1(layers):
    n_in = layers[0][0].shape[0]
    enc = []
    for li, (Wb, thr) in enumerate(layers):
        mode = 1 if li == len(layers) - 1 else 0
        wbits = [[int(Wb[i, j] > 0) for i in range(Wb.shape[0])] for j in range(Wb.shape[1])]
        assert all(-32768 <= int(t) <= 32767 for t in thr)
        enc.append(gm1_ref.encode_bin_layer(Wb.shape[0], mode, [int(t) for t in thr], wbits))
    return gm1_ref.encode_model(n_in, enc)


def go_str(b):
    return '"' + "".join("\\x%02x" % c for c in b) + '"'


def go_hist(hist):
    return "[]Tx{" + ", ".join('{%d, "%s", %d, %d}' % (a, to, h, t) for a, to, h, t in hist) + "}"


def go_strs(xs):
    return "[]string{" + ", ".join('"%s"' % x for x in xs) + "}"


def hand_cases():
    """spike hand cases + v2 vault state (invented but fixed) + one address-poisoning case."""
    out = []
    for c in json.load(open(os.path.join(HERE, "cases.json"))):
        hist = [tuple(h) for h in c["hist"]]
        wc, ws = ring_totals(hist, c["now_t"])
        confirmed = sorted(set(h[1] for h in hist))
        out.append(dict(c, hist=hist, confirmed=confirmed, week_count=wc, week_sum=ws, week_ref=200_000_000,
                        owner_t=c["now_t"] - (2 * 86400 if c["intent"] == "BLOCK" else 6 * 3600)))
    rent = out[0]
    land = rent["to"]
    look = land[:7] + "q" * (len(land) - 7 - 4) + land[-4:]
    out.append(dict(rent, name="poison_lookalike", intent="BLOCK", to=look))
    # exact-boundary cases for every new threshold (each sits ON the cut; a >= vs > mutation flips it)
    for g in (3600, 86400, 604800):
        out.append(dict(rent, name="owner_gap_%d" % g, intent="-", owner_t=rent["now_t"] - g))
        out.append(dict(rent, name="owner_gap_%d_m1" % g, intent="-", owner_t=rent["now_t"] - g + 1))
    for wc in (8, 32):
        out.append(dict(rent, name="week_count_%d" % wc, intent="-", week_count=wc))
        out.append(dict(rent, name="week_count_%d_m1" % wc, intent="-", week_count=wc - 1))
    for k in (50, 90):   # (ws + A)*100 == W*k exactly
        W = 400_000_000
        out.append(dict(rent, name="week_amt_%d" % k, intent="-", week_ref=W, week_sum=W * k // 100 - rent["A"]))
        out.append(dict(rent, name="week_amt_%d_m1" % k, intent="-", week_ref=W, week_sum=W * k // 100 - rent["A"] - 1))
    out.append(dict(rent, name="week_ref_unset", intent="-", week_ref=0, week_sum=10**15))
    out.append(dict(rent, name="near_exact_confirmed", intent="-", to=land))
    out.append(dict(rent, name="near_3char_prefix", intent="-", to=land[:6] + "q" * (len(land) - 10) + land[-4:]))
    return out


def main():
    deploy = sys.argv[1]
    gas_groups = sys.argv[2:]
    res = json.load(open(os.path.join(OUT, "results.json")))
    margin = res["groups"][deploy]["margin"]
    sp = data.load()
    layers = pickle.load(open(os.path.join(OUT, "runs", "_best_%s.pkl" % deploy), "rb"))
    model = to_gm1(layers)
    rep = ["deploy group %s, margin %d, GM1 %d bytes, sha256 %s" % (deploy, margin, len(model),
                                                                     hashlib.sha256(model).hexdigest())]

    # ---- Python GM1 reference == numpy integer net on ALL test and shifted inputs
    for split in ("test", "shifted"):
        X = sp[split]["X"]
        S = bnn.int_scores(X, layers)
        mism = 0
        for i in range(len(X)):
            r = gm1_ref.evaluate(model, F.pack(X[i].tolist()))
            if r["scores"] != S[i].tolist() or r["argmax"] != int(np.argmax(S[i])):
                mism += 1
        rep.append("python GM1 reference vs numpy on all %d %s inputs: %d mismatches" % (len(X), split, mism))
        assert mism == 0

    # ---- goldens: 1000 test + 300 shifted (fixed rng), stored with scores + policy decision
    rng = np.random.default_rng(15)
    vecs = []
    for split, k in (("test", 1000), ("shifted", 300)):
        X = sp[split]["X"]
        for i in rng.choice(len(X), k, replace=False):
            inp = F.pack(X[i].tolist())
            r = gm1_ref.evaluate(model, inp)
            dec = int(P.decide(np.array([r["scores"]]), np.array([X[i, P.NEAR_BIT]]), margin)[0])
            vecs.append({"in": inp.hex(), "scores": r["scores"], "argmax": r["argmax"], "decision": dec})
    json.dump({"model": deploy, "margin": margin, "vectors": vecs}, open(os.path.join(OUT, "golden.json"), "w"))
    open(os.path.join(OUT, "walletguard.gm1"), "wb").write(model)
    open(os.path.join(OUT, "walletguard.gm1.hex"), "w").write(model.hex() + "\n")

    # ---- feature-parity cases (raw vault state -> bits -> decision)
    rows = []
    for c in hand_cases():
        rows.append(c)
    for split, k in (("test", 150), ("shifted", 80)):
        raw = sp[split]["raw"]
        idx = list(rng.choice(len(raw), k, replace=False))
        idx += [i for i, e in enumerate(raw) if e["scen"] == "poison_lookalike"][:10]
        for i in idx:
            rows.append(dict(raw[i], name="%s%05d" % (split[:2], i)))
    fc = []
    for c in rows:
        bits = F.extract_ex(c)
        inp = F.pack(bits)
        r = gm1_ref.evaluate(model, inp)
        dec = int(P.decide(np.array([r["scores"]]), np.array([bits[P.NEAR_BIT]]), margin)[0])
        fc.append((c, inp, dec, r["scores"]))
        if c.get("intent", "-") != "-":
            rep.append("case %-22s -> %-6s scores %s (intended %s)" % (c["name"], P.NAMES[dec], r["scores"], c["intent"]))
    rep.append("feature-parity cases: %d (incl. %d with the near-match bit set)" % (len(fc), sum(1 for c in fc if c[1][7] & 1)))

    # ---- Python-side mutation: flip one byte of the first output-layer weight word
    off = output_weight_offset(model)
    mut = bytearray(model)
    mut[off] ^= 0x01
    changed = sum(1 for v in vecs if gm1_ref.evaluate(bytes(mut), bytes.fromhex(v["in"]))["scores"] != v["scores"])
    rep.append("python mutation (byte %d ^= 1): %d of %d goldens change" % (off, changed, len(vecs)))
    assert changed > 0

    # ---- Gno files
    write_model_gno(GNO, model, deploy, margin)
    with open(os.path.join(GNO, "golden_gen_test.gno"), "w") as f:
        f.write("package walletguard\n\n// Code generated by export.py. DO NOT EDIT.\n\n")
        f.write("const mutOffset = %d\n\n" % off)
        f.write("type golden struct {\n\tin       string\n\targmax   int\n\tdecision int\n\tscores   []int\n}\n\n")
        f.write("var goldens = []golden{\n")
        for v in vecs:
            f.write("\t{%s, %d, %d, []int{%s}},\n" % (go_str(bytes.fromhex(v["in"])), v["argmax"], v["decision"],
                                                      ", ".join(map(str, v["scores"]))))
        f.write("}\n\n")
        f.write("type fcase struct {\n\tname     string\n\thist     []Tx\n\tamount   int64\n\tto       string\n"
                "\tbal      int64\n\tnowT     int64\n\tvs       *VaultState\n\tbits     string\n\tdecision int\n}\n\n")
        f.write("var fcases = []fcase{\n")
        for c, inp, dec, _ in fc:
            vs = "&VaultState{%s, %d, %d, %d, %d}" % (go_strs(c["confirmed"]), c["week_count"], c["week_sum"],
                                                       c["week_ref"], c["owner_t"])
            f.write('\t{"%s", %s, %d, "%s", %d, %d, %s, %s, %d},\n' % (
                c["name"], go_hist(c["hist"]), c["A"], c["to"], c["B"], c["now_t"], vs, go_str(inp), dec))
        f.write("}\n")
    write_probe(GNO, sp)
    open(os.path.join(OUT, "export_report.txt"), "w").write("\n".join(rep) + "\n")
    print("\n".join(rep))

    # ---- gas-probe packages: original evaluator + one model each + the same 100 probe inputs
    for g in gas_groups:
        L = pickle.load(open(os.path.join(OUT, "runs", "_best_%s.pkl" % g), "rb"))
        m = to_gm1(L)
        d = os.path.join(GAS, g)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for fn in ("gm1.gno", "features.gno", "gnomod.toml"):
            shutil.copy(os.path.join(GNO, fn), d)
        write_model_gno(d, m, g, res["groups"][g]["margin"])
        write_probe(d, sp)
        print("gas package %s: %d bytes, %d neurons" % (g, len(m), bnn.n_neurons(L)))


def output_weight_offset(model):
    _, layers = gm1_ref.parse(model)
    p = 7
    for L in layers[:-1]:
        _, n_in, _, neurons = L
        p += 6 + len(neurons) * (2 + 8 * ((n_in + 63) // 64))
    return p + 6 + 2   # first byte of class-0 weight word in the output layer


def write_model_gno(d, model, name, margin):
    with open(os.path.join(d, "model.gno"), "w") as f:
        f.write("package walletguard\n\n// Code generated by export.py. DO NOT EDIT.\n// %s GM1, %d bytes, sha256 %s\n"
                % (name, len(model), hashlib.sha256(model).hexdigest()))
        f.write("const ModelGM1 = %s\n\nconst AllowMargin = %d\n" % (go_str(model), margin))


def write_probe(d, sp):
    X = sp["test"]["X"]
    idx = np.random.default_rng(100).choice(len(X), 100, replace=False)
    with open(os.path.join(d, "probe_gen_test.gno"), "w") as f:
        f.write("package walletguard\n\nimport \"testing\"\n\n// Code generated by export.py. 100 fixed TEST inputs.\n")
        f.write("var probeIn = []string{\n")
        for i in idx:
            f.write("\t%s,\n" % go_str(F.pack(X[i].tolist())))
        f.write("}\n\n")
        f.write("func TestGasBNN100(t *testing.T) {\n\tfor i := 0; i < 100; i++ {\n\t\tguard.Eval(probeIn[i])\n\t}\n}\n\n")
        f.write("func TestGasLoop100(t *testing.T) {\n\tfor i := 0; i < 100; i++ {\n\t\t_ = probeIn[i]\n\t}\n}\n")


if __name__ == "__main__":
    main()
