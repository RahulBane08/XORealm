"""Publish the XORealm models on the Model Hub: upload, listing, test cases.

usage: XOREALM_NET=local|onyx|mainnet python3 -I tools/publish.py [wallet|tictactoe|digits ...]

Idempotent: upload.py skips a model the hub already holds, the listing is set
only when the model has none, and test cases are added until the model holds
the planned number. The expected class of a test case is the engine's own
argmax over the raw scores (what SelfTest compares), taken from the goldens.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402
import upload  # noqa: E402

ROOT = os.path.join(HERE, "..")
LICENSE = "see repository"

MODELS = {
    "wallet": dict(
        path="models/wallet/wallet-v2.gm1", name="wallet-v2", golden="models/wallet/golden.json", tests=6,
        title="Agent payment risk (wallet v2)", tag="wallet-risk",
        desc="Scores a proposed agent payment from 64 bits of the wallet's own history. "
             "Trained on simulated wallet histories; 91.3% test accuracy. Used by the XORealm agent vault.",
        infmt="64 feature bits, 8 bytes hex, LSB-first (docs/FEATURES.md)", labels="allow,review,block",
        test_gas=30_000_000),
    "tictactoe": dict(
        path="models/tictactoe/ttt.gm1", name="tictactoe", golden="models/tictactoe/golden.json", tests=6,
        title="Tic-tac-toe move scorer (plays O)", tag="game",
        desc="Scores the 9 cells for O. Trained on every position labelled by minimax: 99.28% agreement, "
             "and never loses as O (exhaustive check). Play the best empty cell.",
        infmt="18 bits, 3 bytes hex, LSB-first: bit i = X on cell i, bit 9+i = O on cell i",
        labels="c0,c1,c2,c3,c4,c5,c6,c7,c8", test_gas=60_000_000),
    "digits": dict(
        path="models/digits/digits-784-1024-1024-10.gm1", name="digits-1024",
        golden="models/digits/digits-784-1024-1024-10_golden.json", tests=3,
        title="Handwritten digit reader (784-1024-1024-10)", tag="vision",
        desc="Reads a 28x28 black-and-white digit. MNIST test accuracy 98.34%. Used by the XORealm digits app.",
        infmt="784 bits, 98 bytes hex, row-major, LSB-first, 1 = ink", labels="0,1,2,3,4,5,6,7,8,9",
        test_gas=250_000_000),  # one AddTest of the 1024-1024 net used 157.7M on Onyx (15 Dec)
}


def ints(s):
    return [int(x) for x in re.findall(r"-?\d+", s)]


def cases(golden, n):
    out = []
    for v in json.load(open(os.path.join(ROOT, golden)))["vectors"][:n]:
        s = v["scores"]
        out.append((v.get("in", v.get("input_hex")), max(range(len(s)), key=lambda i: (s[i], -i))))
    return out


def publish(label, m, log, key="citadel-deployer"):
    os.environ.setdefault("XOREALM_STORE", "hub")
    mid = upload.main(os.path.join(ROOT, m["path"]), m["name"])
    hub = chain.realm("hub")
    d, err = chain.qeval("%s.Listing(%d)" % (hub, mid))
    if err:
        sys.exit("Listing query failed: %s" % err)
    if d.split("\n")[0].strip() in ('( string)', '("" string)'):
        r = chain.call(log, key, hub, "SetListing",
                       [mid, m["title"], m["tag"], m["desc"], m["infmt"], m["labels"], LICENSE, 0], gas=60_000_000)  # 34.4M for digits-1024
        print("SetListing:", "ok" if r["ok"] else r.get("error"), r.get("tx"))
    d, _ = chain.qeval("%s.Tests(%d)" % (hub, mid))
    have = ints(d)[0]
    for inp, exp in cases(m["golden"], m["tests"])[have:]:
        r = chain.call(log, key, hub, "AddTest", [mid, inp, exp], gas=m["test_gas"])
        print("AddTest:", "ok" if r["ok"] else r.get("error"), r.get("gas_used"), r.get("tx"))
    d, _ = chain.qeval("%s.SelfTest(%d, 0, %d)" % (hub, mid, m["tests"]))
    print("%s: model %d, SelfTest %s" % (label, mid, " ".join(map(str, ints(d)[:2]))))
    return mid


def main(names):
    net = os.environ.get("XOREALM_NET", "local")
    os.makedirs(os.path.join(ROOT, "build", "logs"), exist_ok=True)
    log = open(os.path.join(ROOT, "build", "logs", "publish-%s.log" % net), "a")
    for n in names or list(MODELS):
        print("==", n)
        publish(n, MODELS[n], log)


if __name__ == "__main__":
    main(sys.argv[1:])
