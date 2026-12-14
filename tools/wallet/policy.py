"""Vault decision policy over the 3 integer scores, and the metrics used everywhere.

decide(scores, near, margin):
  1. risk-first ties: if s_BLOCK is a maximum -> BLOCK; elif s_REVIEW is a maximum -> REVIEW;
  2. else ALLOW is the strict maximum: ALLOW only if s_ALLOW - max(s_REVIEW, s_BLOCK) >= margin, else REVIEW;
  3. near-match bit set -> at least REVIEW.
margin = 1 is plain risk-first argmax. The margin is tuned on VALIDATION with COST below.
"""
import numpy as np

NAMES = ["ALLOW", "REVIEW", "BLOCK"]
NEAR_BIT = 56

# cost[true][pred]: invented, written down before tuning. A drainer that is ALLOWed is the disaster.
COST = np.array([[0, 1, 3],      # true ALLOW : friction 1, hard block 3
                 [3, 0, 1],      # true REVIEW: silently allowed 3, over-blocked 1
                 [20, 2, 0]])    # true BLOCK : allowed 20, only held for review 2


def decide(S, near, margin=2):
    S = np.asarray(S)
    top = S.max(1)
    d = np.where(S[:, 2] == top, 2, np.where(S[:, 1] == top, 1, 0))
    lead = S[:, 0] - np.maximum(S[:, 1], S[:, 2])
    d = np.where((d == 0) & (lead < margin), 1, d)
    d = np.where((d == 0) & (near == 1), 1, d)
    return d


def force_near(pred, near):
    return np.where((pred == 0) & (near == 1), 1, pred)


def metrics(y, p):
    m = np.zeros((3, 3), dtype=int)
    np.add.at(m, (y, p), 1)
    drn, nrm = y == 2, y == 0
    return {
        "acc": float((y == p).mean()),
        "drain_blocked": float((p[drn] == 2).mean()),
        "drain_flagged": float((p[drn] >= 1).mean()),
        "drain_allowed": int((p[drn] == 0).sum()),
        "normal_blocked": float((p[nrm] == 2).mean()),
        "normal_flagged": float((p[nrm] >= 1).mean()),
        "review_allowed": float((p[y == 1] == 0).mean()),
        "cost": float(COST[y, p].sum() / len(y)),
        "confusion": m.tolist(),
    }


def per_scenario(y, p, scen):
    out = {}
    for s in sorted(set(scen)):
        k = scen == s
        out[s] = {"n": int(k.sum()), "acc": float((p[k] == y[k]).mean()),
                  "pred": np.bincount(p[k], minlength=3).tolist(), "label": NAMES[int(y[k][0])]}
    return out


def tune_margin(S, near, y, margins=range(1, 9)):
    """choose the ALLOW margin on validation by mean COST (ties -> smaller margin)."""
    best = None
    rows = []
    for m in margins:
        c = metrics(y, decide(S, near, m))["cost"]
        rows.append((m, c))
        if best is None or c < best[1] - 1e-12:
            best = (m, c)
    return best[0], rows
