"""Live scenario: the XORealm story on a real chain, every step a real transaction or query.

usage: XOREALM_NET=local|onyx|mainnet python3 -I tools/scenario.py

Steps (keys from the local keyring: citadel-deployer, citadel-owner, citadel-agent;
recipients: the rec1 and rec2 test addresses):
  1. models: publish the wallet, tic-tac-toe and 1024-1024 digit nets on the Model Hub
     with listings and test cases; SelfTest each (tools/publish.py)
  2. digits: Record a golden digit, then replay its receipt with a free qeval
  3. tamper: upload a copy of the wallet net with one bit flipped but the original
     hash declared -> Finish is rejected with "hub: hash mismatch"
  4. vault: Create, Deposit, ConfirmRecipient(rec1)
  5. an ordinary payment to the confirmed recipient -> ALLOW, paid
  6. a large payment to a new address -> REVIEW, held; the owner approves it
  7. replay both receipts with free qeval queries (vault.Replay, hub.Eval)
  8. tic-tac-toe: one full game (X takes the lowest empty cell), every AI move
     replayed with a free qeval; then the hub's usage counts

Amounts for steps 5 and 6 are chosen with the free Preview query before sending,
and the chosen amounts are printed: the script shows real decisions on real state;
it picks which payments to make.

Writes build/evidence-<net>-hub.json (tx hashes, gas, heights, query results) and a
log in build/logs/scenario-<net>.log.
"""
import base64
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain  # noqa: E402
import gm1ref  # noqa: E402
import publish  # noqa: E402
import upload  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REC1 = "g1f5v5mc9nyrcmqvaxc0enpjq4wxhqzysj6n9slg"
REC2 = "g1gd89vdm08jxhwx2t0y7qfldpl2chmnm25prmpf"
AGENT = "g1rgwcflnzgqa7x5kgdnhvrxhld7z6xldu7w73dp"
GNOT = 1_000_000

ev = {"net": os.environ.get("XOREALM_NET", "local"), "steps": []}
log = None


def step(name, r=None, **kw):
    rec = {"step": name, **kw}
    if r is not None:
        rec.update({k: r.get(k) for k in ("ok", "tx", "height", "gas_used", "gas_wanted", "storage_delta", "error", "data")})
    ev["steps"].append(rec)
    status = "OK " if (r is None or r.get("ok") or kw.get("rejected")) else "ERR"
    print("%s %-38s %s" % (status, name, " ".join("%s=%s" % (k, v) for k, v in rec.items()
                                                    if k in ("gas_used", "tx", "data", "error", "result") and v)))
    return rec


def must(r, what):
    if not r["ok"]:
        step(what, r)
        sys.exit("stopped: %s failed: %s" % (what, r.get("error")))
    return r


def ints(s):
    return [int(x) for x in re.findall(r"-?\d+", s or "")]


def q(expr):
    d, err = chain.qeval(expr)
    if err:
        raise RuntimeError("qeval %s: %s" % (expr[:80], err))
    return d


def main():
    global log
    os.makedirs(os.path.join(ROOT, "build", "logs"), exist_ok=True)
    log = open(os.path.join(ROOT, "build", "logs", "scenario-%s.log" % ev["net"]), "a")
    reg, dig, vlt = chain.realm("hub"), chain.realm("digits"), chain.realm("vault")
    ttt = chain.realm("tictactoe")

    # 1. models on the hub, with listings and test cases
    ids = {n: publish.publish(n, publish.MODELS[n], log) for n in ("wallet", "tictactoe", "digits")}
    wallet_id, digits_id, ttt_id = ids["wallet"], ids["digits"], ids["tictactoe"]
    step("models published on the hub", result=" ".join("%s=%d" % kv for kv in ids.items()))
    for n, mid in ids.items():
        step("qeval hub.SelfTest(%s)" % n, result=" ".join(q("%s.SelfTest(%d, 0, %d)" % (reg, mid, publish.MODELS[n]["tests"])).split()))

    # 2. digits: record + replay
    g = json.load(open(os.path.join(ROOT, "models/digits/digits-784-1024-1024-10_golden.json")))["vectors"][0]
    r = must(chain.call(log, "citadel-deployer", dig, "Record", [g["input_hex"]], gas=60_000_000), "digits.Record")
    n = ints(r["data"])[0]
    step("digits.Record (label %d)" % g["label"], r)
    replay = q('%s.Classify("%s")' % (dig, g["input_hex"]))
    step("qeval digits.Classify replay", result=replay, receipt=n,
         matches=("class=%d " % g["argmax"]) in replay)

    # 3. tamper: one bit flipped, original hash declared
    # the shipped hash is already registered, so declare the hash of a second valid
    # variant (one threshold byte changed) and send that variant with one bit flipped
    w = open(os.path.join(ROOT, "models/wallet/wallet-v2.gm1"), "rb").read()
    variant = bytearray(w)
    variant[13] ^= 1
    vsha = gm1ref.sha256_hex(bytes(variant))
    tampered = bytearray(variant)
    tampered[100] ^= 1
    r = must(chain.call(log, "citadel-deployer", reg, "Begin", ["tampered-demo", len(tampered), vsha], gas=30_000_000), "hub.Begin (tamper demo)")
    up = ints(r["data"])[0]
    must(chain.call(log, "citadel-deployer", reg, "Append", [up, base64.b64encode(bytes(tampered)).decode()], gas=40_000_000), "hub.Append (tampered bytes)")
    r = chain.call(log, "citadel-deployer", reg, "Finish", [up], gas=60_000_000)
    step("hub.Finish on tampered bytes", r, expected="rejected: hub: hash mismatch",
         rejected=(not r["ok"]) and "hash mismatch" in (r.get("error") or ""))
    must(chain.call(log, "citadel-deployer", reg, "Cancel", [up], gas=30_000_000), "hub.Cancel (tamper demo)")

    # 4. vault
    r = must(chain.call(log, "citadel-owner", vlt, "Create",
                        [AGENT, 5 * GNOT, 12 * GNOT, 40 * GNOT, 6 * GNOT, 5, 30 * 86400, 0], gas=30_000_000), "vault.Create")
    vid = ints(r["data"])[0]
    step("vault.Create", r, vault=vid)
    step("vault.Deposit 30 GNOT", must(chain.call(log, "citadel-owner", vlt, "Deposit", [vid], gas=30_000_000, send="%dugnot" % (30 * GNOT)), "vault.Deposit"))
    step("vault.ConfirmRecipient rec1", must(chain.call(log, "citadel-owner", vlt, "ConfirmRecipient", [vid, REC1], gas=30_000_000), "vault.ConfirmRecipient"))

    # 5./6. choose amounts with the free Preview, then propose
    def preview(to, amount):
        d = q('%s.Preview(%d, "%s", %d)' % (vlt, vid, to, amount))
        return re.findall(r'"(\w+)" string', d)[-1]

    normal = next((a for a in (GNOT // 2, GNOT, 2 * GNOT, GNOT // 4) if preview(REC1, a) == "ALLOW"), None)
    step("Preview picks the ordinary payment", result="ALLOW at %s ugnot to rec1" % normal)
    receipts = []
    if normal:
        r = must(chain.call(log, "citadel-agent", vlt, "Propose", [vid, REC1, normal], gas=60_000_000), "vault.Propose normal")
        receipts.append(ints(r["data"])[-1])
        step("agent pays confirmed recipient", r, verdict=re.findall(r'"(\w+)"', r["data"])[0])
    # the vault now has a history; pick a payment to a new address that the model holds
    odd = next((a for a in (5 * GNOT, 4 * GNOT, 3 * GNOT, 2 * GNOT, GNOT, GNOT // 2) if preview(REC2, a) == "REVIEW"), None)
    step("Preview picks the unusual payment", result="REVIEW at %s ugnot to rec2" % odd)
    if odd:
        r = must(chain.call(log, "citadel-agent", vlt, "Propose", [vid, REC2, odd], gas=60_000_000), "vault.Propose large new")
        receipts.append(ints(r["data"])[-1])
        step("agent pays a new address, large", r, verdict=re.findall(r'"(\w+)"', r["data"])[0])
        step("owner approves the held payment", must(chain.call(log, "citadel-owner", vlt, "Approve", [vid], gas=60_000_000), "vault.Approve"))

    # 7. replays
    for n in receipts:
        info = q("%s.ReceiptInfo(%d, %d)" % (vlt, vid, n))
        fhex = re.findall(r'"([0-9a-f]{16})" string', info)[0]
        step("qeval vault.Replay(%d, %d)" % (vid, n), result=q("%s.Replay(%d, %d)" % (vlt, vid, n)))
        step("qeval hub.Eval(wallet, features)", result=q('%s.Eval(%d, "%s")' % (reg, wallet_id, fhex)))
    status = q("%s.Status(%d)" % (vlt, vid))
    step("qeval vault.Status", result=" ".join(status.split()))

    # 8. tic-tac-toe: one full game, every AI move replayed
    r = must(chain.call(log, "citadel-owner", ttt, "NewGame", [], gas=20_000_000), "tictactoe.NewGame")
    gid = ints(r["data"])[0]
    step("tictactoe.NewGame", r, game=gid)
    board, state = "." * 9, "your move"
    while state == "your move":
        cell = board.index(".")
        r = must(chain.call(log, "citadel-owner", ttt, "Move", [gid, cell], gas=60_000_000), "tictactoe.Move")
        state = re.findall(r'"([^"]*)" string', r["data"])[0]
        step("tictactoe.Move X=%d" % cell, r, ai=ints(r["data"])[0], state=state)
        board = re.findall(r'"([.XO]{9})" string', q("%s.Board(%d)" % (ttt, gid)))[0]
        if ints(r["data"])[0] >= 0:
            m = len([c for c in board if c != "."])
            step("qeval tictactoe.Replay(%d, %d)" % (gid, m), result=q("%s.Replay(%d, %d)" % (ttt, gid, m)))
    step("game over", result=state, board=board)
    for nm, mid in ids.items():
        step("qeval hub.Uses(%s)" % nm, result=" ".join(q("%s.Uses(%d)" % (reg, mid)).split()))

    ev["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = os.path.join(ROOT, "build", "evidence-%s-hub.json" % ev["net"])
    json.dump(ev, open(out, "w"), indent=1)
    print("evidence:", out)


if __name__ == "__main__":
    main()
