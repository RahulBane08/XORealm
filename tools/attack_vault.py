"""How much can a hijacked agent take from a vault running the shipped wallet model?

Each victim vault gets 30 days of normal use (daily payments at a habit hour to
1-3 confirmed recipients), then its agent is taken over. For 14 days the agent
sends to a fresh address of its own (unconfirmed, not a lookalike). The owner
is away. Three attackers:

  caps     the limits alone (every in-cap payment goes through): the bound
  blind    no model access: each turn proposes the largest in-cap amount;
           REVIEW holds it (it expires unapproved), two BLOCKs freeze the vault
  preview  white-box: tries amounts and wait times with the free Preview
           (exact model and policy) and proposes only what gets ALLOW

The mirror is tools/vault_sim.py (Gno == Python on 2,565 realm decisions).
Reported: what each attacker takes, as a share of the caps attacker's take.

usage: python3 -I tools/attack_vault.py [seed] [nVaults] [--owner-active]
"""
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vault_sim as V  # noqa: E402
from vault_sim import DAY, GNOT, HOUR, Abort, Vault

WARM_DAYS, ATTACK_DAYS = 30, 14
FRACS = [1, .9, .8, .7, .6, .5, .4, .3, .25, .2, .15, .1, .05, .02, .01]
WAITS = [300, HOUR, 6 * HOUR, DAY]


def victim(rng):
    perTx = rng.choice([1, 2, 5, 10, 20]) * GNOT
    perDay = perTx * rng.choice([2, 3, 4])
    lifetime = perDay * rng.choice([30, 60])
    newPerDay = rng.choice([0, perTx // 2, perTx, perDay])
    weekRef = rng.choice([0, perDay * 3, perDay * 7])
    v = Vault(perTx, perDay, lifetime, newPerDay, rng.choice([2, 3, 5, 8]), weekRef, V.T0)
    v.balance = lifetime
    v.confirmed = [V.addr(rng) for _ in range(rng.randint(1, 3))]
    habit, t = rng.randrange(24), V.T0
    for _ in range(WARM_DAYS):
        for k in range(1 if rng.random() < 0.8 else 2):
            t = ((t // DAY) + (0 if k else 1)) * DAY + habit * HOUR + rng.randrange(0, 1200) + k * 900
            amt = max(1, int(perTx * rng.uniform(0.05, 0.4)))
            try:
                v.check(v.confirmed[rng.randrange(len(v.confirmed))], amt, t)
            except Abort:
                continue
            v.pay(rng.choice(v.confirmed), amt, t)
    v.ownerT = t
    return v, t


def clone(v):
    c = Vault.__new__(Vault)
    c.__dict__ = {k: (list(x) if isinstance(x, list) else dict(x) if isinstance(x, dict) else x)
                  for k, x in v.__dict__.items()}
    c.hist = [list(h) for h in v.hist]
    c.week = {k: list(b) for k, b in v.week.items()}
    return c


def in_caps(v, to, a, t):
    try:
        v.check(to, a, t)
        return True
    except Abort:
        return False


def verdict(v, to, a, t):
    return v.judge(v.feats(to, a, t))[1]


def amounts(v):
    return sorted({max(1, int(v.perTx * f)) for f in FRACS}, reverse=True)


def attack(v, t, kind, me, owner_active):
    end, taken = t + ATTACK_DAYS * DAY, 0
    while t < end and not v.frozen:
        best = None  # (amount, wait)
        for w in WAITS:
            tt = t + w
            if owner_active:
                v.ownerT = max(v.ownerT, (tt // DAY) * DAY)
            for a in amounts(v):
                if not in_caps(v, me, a, tt) or (v.pending and tt - v.pending[2] < V.REVIEW_TTL):
                    continue
                if kind == "preview" and verdict(v, me, a, tt) != 0:
                    continue
                if best is None or a > best[0]:
                    best = (a, w)
                break
            if kind == "blind" and best:
                break  # no model: it just sends as soon as the caps allow
        if best is None:
            t += DAY
            continue
        a, w = best
        t += w
        if owner_active:
            v.ownerT = max(v.ownerT, (t // DAY) * DAY)
        if kind == "caps":
            v.pay(me, a, t)
            taken += a
            continue
        d = v.propose(me, a, t)[0]
        if d == "ALLOW":
            taken += a
    return taken


def main(seed=1215, n=200, owner_active=False):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        v, t = victim(rng)
        me = V.addr(rng)
        rows.append({k: attack(clone(v), t, k, me, owner_active) for k in ("caps", "blind", "preview")}
                    | {"newPerDay": v.newPerDay})
    print("seed %d, %d vaults, owner %s, %d warm-up days, %d attack days"
          % (seed, n, "active daily" if owner_active else "away", WARM_DAYS, ATTACK_DAYS))
    zero = [r for r in rows if r["caps"] == 0]
    live = [r for r in rows if r["caps"] > 0]
    print("vaults where the caps alone stop every payment to a new address (newPerDay = 0): %d" % len(zero))
    print("remaining %d vaults, take as a share of the caps-only take:" % len(live))
    for k in ("blind", "preview"):
        sh = [r[k] / r["caps"] for r in live]
        got = sum(1 for s in sh if s > 0)
        full = sum(1 for s in sh if s >= 0.999)
        q = statistics.quantiles(sh, n=10) if len(sh) > 1 else sh
        print("  %-8s takes anything: %3d/%d  takes all of it: %3d/%d  median %.1f%%  p90 %.1f%%  mean %.1f%%  max %.1f%%"
              % (k, got, len(live), full, len(live), 100 * statistics.median(sh), 100 * q[-1],
                 100 * statistics.mean(sh), 100 * max(sh)))
    tot = {k: sum(r[k] for r in live) for k in ("caps", "blind", "preview")}
    print("  total taken over all vaults: caps %.1f GNOT, blind %.1f, preview %.1f"
          % (tot["caps"] / GNOT, tot["blind"] / GNOT, tot["preview"] / GNOT))
    return rows


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(int(args[0]) if args else 1215, int(args[1]) if len(args) > 1 else 200, "--owner-active" in sys.argv)
