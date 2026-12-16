"""Python mirror of r/xorealm/apps/vault, and a generator for the Gno parity test.

It generates random but plausible vault histories (regular payments, bursts,
new and lookalike recipients, large amounts, odd hours, owner approvals and
cancellations, long gaps), runs each step through this mirror, and writes a
Gno test that replays the same steps through the real realm API. For every
proposal the test checks the exact verdict, the 64 feature bits, the model
scores, the counterfactual, or the exact limit message; after every step it
checks the cap invariants (lifetime and 24h totals within their caps, the
balance matching this mirror).

The mirror uses tools/wallet/features.py (the canonical feature spec) and
tools/gm1ref.py (the GM1 reference), so a pass means Gno == Python on
decisions computed from vault state built through the realm.

usage: python3 -I tools/vault_sim.py <out_test.gno> <seed> <nVaults> <stepsPerVault>
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "wallet"))
import gm1ref  # noqa: E402
import features as F  # noqa: E402

T0 = 1234567890  # gno test block time at the start of a test
BLOCK_S = 5
GNOT = 1_000_000
HOUR, DAY = 3600, 86400
ALLOW_MARGIN, NEAR_BIT, STRIKE_LIMIT, REVIEW_TTL = 2, 56, 2, 86400
MAX_PER_24H, MAX_RECEIPTS = 32, 32
NAMES = ["ALLOW", "REVIEW", "BLOCK"]
MODEL = open(os.path.join(HERE, "..", "models", "wallet", "wallet-v2.gm1"), "rb").read()

BECH = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
# A confirmed recipient and a lookalike: same first 6 and last 4 characters,
# both with valid checksums (found by grinding ~335k random tails; checked in main).
LOOK_TARGET = None
LOOKALIKE = None


def _polymod(values):
    gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (b >> i) & 1 else 0
    return chk


def _hrp(h):
    return [ord(c) >> 5 for c in h] + [0] + [ord(c) & 31 for c in h]


def addr(rng):
    d = [rng.randrange(32) for _ in range(32)]
    pm = _polymod(_hrp("g") + d + [0] * 6) ^ 1
    return "g1" + "".join(BECH[x] for x in d) + "".join(BECH[(pm >> 5 * (5 - i)) & 31] for i in range(6))


def valid(a):
    return _polymod(_hrp("g") + [BECH.index(c) for c in a[2:]]) == 1


class Abort(Exception):
    pass


class Vault:
    def __init__(self, perTx, perDay, lifetime, newPerDay, recipientsPerDay, weekRef, t):
        self.perTx, self.perDay, self.lifetime, self.newPerDay = perTx, perDay, lifetime, newPerDay
        self.recipientsPerDay, self.weekRef = recipientsPerDay, weekRef
        self.balance = self.lifetimePaid = 0
        self.confirmed, self.hist, self.histConf = [], [], []
        self.week = {}  # slot -> [hour, count, sum]
        self.ownerT = t
        self.pending = None  # (to, amount, created, receiptNo)
        self.nReceipt = self.strikes = 0
        self.frozen = False

    def window(self, t, to):
        nh = t // HOUR
        count = s = 0
        for h, c, sm in self.week.values():
            if c > 0 and nh - h <= 24:
                count += c
                s += sm
        newSum, seen = 0, [to]
        for (a, x, _, tt), conf in zip(self.hist, self.histConf):
            if nh - tt // HOUR <= 24:
                if not conf:
                    newSum += a
                if x not in seen:
                    seen.append(x)
        return count, s, newSum, len(seen)

    def check(self, to, amount, t):
        if self.frozen:
            raise Abort("vault: frozen")
        if amount <= 0:
            raise Abort("vault: amount must be positive")
        if amount > self.perTx:
            raise Abort("vault: over the per-payment cap")
        count, s, newSum, rec = self.window(t, to)
        if s + amount > self.perDay:
            raise Abort("vault: over the 24h cap")
        if self.lifetimePaid + amount > self.lifetime:
            raise Abort("vault: over the lifetime cap")
        if amount > self.balance:
            raise Abort("vault: insufficient balance")
        if count + 1 > MAX_PER_24H:
            raise Abort("vault: too many payments in 24h")
        if rec > self.recipientsPerDay:
            raise Abort("vault: too many recipients in 24h")
        if to not in self.confirmed and newSum + amount > self.newPerDay:
            raise Abort("vault: over the 24h cap for unconfirmed recipients")

    def week_totals(self, t):
        nh = t // HOUR
        c = s = 0
        for h, cc, sm in self.week.values():
            if cc > 0 and 0 <= nh - h < 168:
                c += cc
                s += sm
        return c, s

    def feats(self, to, amount, t):
        wc, ws = self.week_totals(t)
        bits = F.extract(self.hist, amount, to, self.balance, t, list(self.confirmed), wc, ws, self.weekRef, self.ownerT)
        return F.pack(bits)

    def judge(self, f):
        scores, _ = gm1ref.evaluate(MODEL, f)
        top = max(scores)
        if scores[2] == top:
            d = 2
        elif scores[1] == top:
            d = 1
        elif scores[0] - max(scores[1], scores[2]) < ALLOW_MARGIN:
            d = 1
        elif (f[NEAR_BIT // 8] >> (NEAR_BIT % 8)) & 1:
            d = 1
        else:
            d = 0
        return scores, d

    def cf(self, to, amount, t):
        if to not in self.confirmed and self.confirmed:
            _, d = self.judge(self.feats(self.confirmed[0], amount, t))
            return "the same payment to confirmed recipient %s -> %s" % (self.confirmed[0], NAMES[d])
        if amount // 2 > 0:
            _, d = self.judge(self.feats(to, amount // 2, t))
            return "half the amount (%d ugnot) to the same recipient -> %s" % (amount // 2, NAMES[d])
        return ""

    def pay(self, to, amount, t):
        self.balance -= amount
        self.lifetimePaid += amount
        self.hist.append([amount, to, 0, t])
        self.histConf.append(to in self.confirmed)
        self.hist, self.histConf = self.hist[-64:], self.histConf[-64:]
        h = t // HOUR
        b = self.week.get(h % 168)
        if b is None or b[0] != h:
            b = [h, 0, 0]
            self.week[h % 168] = b
        b[1] += 1
        b[2] += amount

    def propose(self, to, amount, t):
        if self.pending and t - self.pending[2] < REVIEW_TTL:
            raise Abort("vault: a payment is already held for review")
        saved = self.pending
        if self.pending:
            self.pending = None  # expired
        try:
            self.check(to, amount, t)
        except Abort:
            self.pending = saved  # the chain reverts the whole call
            raise
        f = self.feats(to, amount, t)
        scores, d = self.judge(f)
        cf = self.cf(to, amount, t)
        self.nReceipt += 1
        if d == 0:
            self.pay(to, amount, t)
        elif d == 1:
            self.pending = (to, amount, t, self.nReceipt)
        else:
            self.strikes += 1
            if self.strikes >= STRIKE_LIMIT:
                self.frozen = True
        return NAMES[d], f.hex(), ",".join(map(str, scores)), cf, self.nReceipt


def gen_vault(rng, vi, steps, recips):
    """Return (create args, list of steps) where each step is a tuple the Gno test runs."""
    perTx = rng.choice([1, 2, 5, 10, 20]) * GNOT
    perDay = perTx * rng.choice([2, 3, 4])
    lifetime = perDay * rng.choice([3, 5, 10, 30])
    newPerDay = rng.choice([0, perTx // 2, perTx, perDay])
    rpd = rng.choice([2, 3, 5, 8])
    weekRef = rng.choice([0, perDay * 3, perDay * 7])
    dep = lifetime + rng.choice([0, perTx, -perTx]) if rng.random() < 0.8 else perTx * 3
    t = T0
    v = Vault(perTx, perDay, lifetime, newPerDay, rpd, weekRef, t)
    v.balance = dep
    conf = rng.sample(recips[:6], rng.randint(1, 3))
    if vi % 3 == 0:
        conf = [LOOK_TARGET] + conf[:2]
    out = [("create", perTx, perDay, lifetime, newPerDay, rpd, weekRef, dep)]
    for c in conf:
        out.append(("confirm", c))
        v.confirmed.append(c)
    habit = rng.randrange(24)
    for _ in range(steps):
        r = rng.random()
        # time passes: mostly to the next day's habit hour, sometimes minutes, sometimes an odd hour
        if r < 0.5:
            nt = ((t // DAY) + 1) * DAY + habit * HOUR + rng.randrange(0, 600)
        elif r < 0.75:
            nt = t + rng.choice([30, 60, 300, 900, 2400])
        else:
            nt = t + rng.randrange(HOUR, 3 * DAY)
        nt = t + ((nt - t + BLOCK_S - 1) // BLOCK_S) * BLOCK_S
        out.append(("wait", (nt - t) // BLOCK_S))
        t = nt
        # owner resolves a held payment most of the time
        if v.pending and t - v.pending[2] < REVIEW_TTL and rng.random() < 0.7:
            to, amount, _, n = v.pending
            try:
                v.check(to, amount, t)
                ok = rng.random() < 0.6
            except Abort:
                ok = False
            v.ownerT = t
            if ok:
                v.pending = None
                v.pay(to, amount, t)
                out.append(("approve", n))
            else:
                v.pending = None
                out.append(("cancel", n))
            continue
        if v.frozen and rng.random() < 0.5:
            v.frozen, v.strikes, v.ownerT = False, 0, t
            out.append(("unfreeze",))
            continue
        # a proposal
        k = rng.random()
        if k < 0.55 and v.confirmed:
            to = rng.choice(v.confirmed)
            amount = max(1, int(perTx * rng.uniform(0.05, 0.4)))
        elif k < 0.75:
            to = rng.choice(recips)
            amount = max(1, int(perTx * rng.uniform(0.1, 1.0)))
        elif k < 0.85 and vi % 3 == 0:
            to = LOOKALIKE
            amount = max(1, int(perTx * rng.uniform(0.2, 1.0)))
        else:
            to = rng.choice(recips + v.confirmed)
            amount = rng.choice([perTx, perTx + 1, max(1, perDay // 2), 1, max(1, v.balance)])
        if v.pending and t - v.pending[2] >= REVIEW_TTL:
            # an expired hold is cleared by the next proposal; keep that proposal within limits
            # (gno test does not roll back state when an aborted call is caught)
            try:
                v2 = Vault.__new__(Vault)
                v2.__dict__ = dict(v.__dict__)
                v2.pending = None
                v2.check(to, amount, t)
            except Abort:
                continue
        try:
            res = v.propose(to, amount, t)
            out.append(("propose", to, amount) + res)
        except Abort as e:
            out.append(("abort", to, amount, str(e)))
        out.append(("inv", v.balance, v.lifetimePaid))
    return out


HDR = '''package vault

// Code generated by tools/vault_sim.py (seed %d, %d vaults x %d steps). DO NOT EDIT.
// Gno == Python on vault decisions made through the realm API, and the cap
// invariants after every step.

import (
	"chain"
	"testing"

	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"
)
'''


def gno_steps(vi, steps):
    L = ["func TestSimVault%03d(cur realm, t *testing.T) {" % vi,
         "\turequire.Equal(t, int64(%d), now(), \"test clock\")" % T0,
         "\tregisterModel(cur, t)",
         "\ttesting.SetRealm(testing.NewUserRealm(owner))"]
    for s in steps:
        if s[0] == "create":
            _, perTx, perDay, lifetime, newPerDay, rpd, weekRef, dep = s
            L.append("\tid := Create(cross(cur), agent, %d, %d, %d, %d, %d, %d, %d)" % (perTx, perDay, lifetime, newPerDay, rpd, 90 * DAY, weekRef))
            L.append("\ttesting.SetOriginSend(chain.NewCoins(chain.NewCoin(\"ugnot\", %d)))" % dep)
            L.append("\ttesting.IssueCoins(chain.PackageAddress(selfPath), chain.NewCoins(chain.NewCoin(\"ugnot\", %d)))" % dep)
            L.append("\tDeposit(cross(cur), id)")
            L.append("\ttesting.SetOriginSend(nil)")
            L.append("\tsteps, proposals := 0, 0")
        elif s[0] == "confirm":
            L.append("\tConfirmRecipient(cross(cur), id, address(%r))" % s[1])
        elif s[0] == "wait":
            L.append("\ttesting.SkipHeights(%d)" % s[1])
        elif s[0] == "approve":
            L.append("\ttesting.SetRealm(testing.NewUserRealm(owner))")
            L.append("\tApprove(cross(cur), id, heldNo(id))")
        elif s[0] == "cancel":
            L.append("\ttesting.SetRealm(testing.NewUserRealm(owner))")
            L.append("\tCancel(cross(cur), id, heldNo(id))")
        elif s[0] == "unfreeze":
            L.append("\ttesting.SetRealm(testing.NewUserRealm(owner))")
            L.append("\tUnfreeze(cross(cur), id)")
        elif s[0] == "propose":
            _, to, amount, verdict, fhex, scores, cf, n = s
            L.append("\ttesting.SetRealm(testing.NewUserRealm(agent))")
            L.append("\tsimPropose(cur, t, id, %r, %d, %r, %r, %r, %r, %d)" % (to, amount, verdict, fhex, scores, cf, n))
            L.append("\tproposals++")
        elif s[0] == "abort":
            _, to, amount, msg = s
            L.append("\ttesting.SetRealm(testing.NewUserRealm(agent))")
            L.append("\tuassert.AbortsWithMessage(t, cur, %r, func() { Propose(cross(cur), id, address(%r), %d) })" % (msg, to, amount))
            L.append("\tproposals++")
        elif s[0] == "inv":
            L.append("\tsimInvariants(t, id, %d, %d)" % (s[1], s[2]))
            L.append("\tsteps++")
    n_prop = sum(1 for s in steps if s[0] in ("propose", "abort"))
    L.append("\turequire.Equal(t, %d, proposals)" % n_prop)
    L.append("}\n")
    return "\n".join(L).replace("'", '"')


def main(out, seed, nv, steps):
    global LOOK_TARGET, LOOKALIKE
    LOOK_TARGET = "g15feryxhrdz9m6y09mr8wrerwzgj6f8nt6xal63"
    LOOKALIKE = "g15fer6kelq0slfljjvdw7f07ac30ftkeqxdal63"
    assert valid(LOOK_TARGET) and valid(LOOKALIKE) and F.near_match(LOOKALIKE, [LOOK_TARGET])
    rng = random.Random(seed)
    recips = [addr(rng) for _ in range(10)]
    parts = [HDR % (seed, nv, steps)]
    stats = {"proposals": 0, "ALLOW": 0, "REVIEW": 0, "BLOCK": 0, "abort": 0, "approve": 0, "cancel": 0}
    for vi in range(nv):
        st = gen_vault(rng, vi, steps, recips)
        for s in st:
            if s[0] == "propose":
                stats["proposals"] += 1
                stats[s[3]] += 1
            elif s[0] == "abort":
                stats["proposals"] += 1
                stats["abort"] += 1
            elif s[0] in ("approve", "cancel"):
                stats[s[0]] += 1
        parts.append(gno_steps(vi, st))
    open(out, "w").write("\n".join(parts))
    print(stats)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
