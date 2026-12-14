"""Train the tic-tac-toe move model: 18 bits (X cells, O cells) -> hidden -> 9 move scores.

The player is X and moves first; the model plays O. Labels come from minimax on
every reachable position where O is to move: a move is correct when it keeps
the best game value for O. The realm plays the highest-scoring EMPTY cell
(ties -> lowest index, the engine's rule), so that is what is measured here.

Measured, not claimed: (1) agreement = share of O-to-move positions where the
chosen move is minimax-optimal; (2) never-loses = the model as O against every
possible X move sequence; the number of lines X can win is reported.

usage: uv run --with numpy python3 -I tools/tictactoe/train.py [hidden] [seeds] [out_dir]
writes models/tictactoe/ttt.gm1 and models/tictactoe/golden.json
"""
import hashlib
import json
import os
import sys
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "wallet"))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np  # noqa: E402
import bnn  # noqa: E402
import gm1ref  # noqa: E402
from export import to_gm1  # noqa: E402

REACH_W = 4  # chosen 15 Dec: with 1024 hidden, seed 0 gives 0 X-winning lines
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def winner(b):
    for a, c, d in LINES:
        if b[a] and b[a] == b[c] == b[d]:
            return b[a]
    return 0


@lru_cache(None)
def value(b, turn):
    """Game value for O (+1 win, 0 draw, -1 loss) with `turn` (1=X, 2=O) to move."""
    w = winner(b)
    if w:
        return 1 if w == 2 else -1
    if all(b):
        return 0
    vals = [value(b[:i] + (turn,) + b[i + 1:], 3 - turn) for i in range(9) if not b[i]]
    return max(vals) if turn == 2 else min(vals)


def best_moves(b):
    v = value(b, 2)
    return [i for i in range(9) if not b[i] and value(b[:i] + (2,) + b[i + 1:], 1) == v]


def o_positions():
    """Every reachable non-terminal position with O to move (X moved first)."""
    seen, out, stack = set(), [], [((0,) * 9, 1)]
    while stack:
        b, turn = stack.pop()
        if (b, turn) in seen or winner(b) or all(b):
            continue
        seen.add((b, turn))
        if turn == 2:
            out.append(b)
        for i in range(9):
            if not b[i]:
                stack.append((b[:i] + (turn,) + b[i + 1:], 3 - turn))
    return sorted(out)


def reachable_optimal():
    """O-to-move positions reachable when X plays anything and O plays any minimax-optimal move.
    A model that is optimal on all of them never loses: its own play stays inside this set."""
    seen, stack = set(), [(0,) * 9]
    while stack:
        b = stack.pop()
        for i in range(9):
            if b[i]:
                continue
            nb = b[:i] + (1,) + b[i + 1:]
            if winner(nb) or all(nb) or nb in seen:
                continue
            seen.add(nb)
            for m in best_moves(nb):
                ob = nb[:m] + (2,) + nb[m + 1:]
                if not (winner(ob) or all(ob)):
                    stack.append(ob)
    return seen


def bits(b):
    return [int(c == 1) for c in b] + [int(c == 2) for c in b]


def choose(scores, b):
    """The realm's rule: highest score among empty cells, ties -> lowest index."""
    best = -1
    for i in range(9):
        if not b[i] and (best < 0 or scores[i] > scores[best]):
            best = i
    return best


def x_win_lines(model):
    """Count X move sequences that beat the model playing O."""
    def play(b):
        if winner(b) or all(b):
            return int(winner(b) == 1)
        n = 0
        for i in range(9):
            if not b[i]:
                nb = b[:i] + (1,) + b[i + 1:]
                if winner(nb) or all(nb):
                    n += int(winner(nb) == 1)
                    continue
                s, _ = gm1ref.evaluate(model, gm1ref.pack_bits(bits(nb)))
                m = choose(s, nb)
                n += play(nb[:m] + (2,) + nb[m + 1:])
        return n
    return play((0,) * 9)


def main(hidden, seeds, out=None):
    pos = o_positions()
    X = np.array([bits(b) for b in pos], dtype=np.int8)
    opt = [best_moves(b) for b in pos]
    y = np.array([o[0] for o in opt])
    teacher = np.full((len(pos), 9), -30.0)  # soft target: uniform over the optimal moves
    for k, o in enumerate(opt):
        teacher[k, o] = 0.0
    # the positions the model can actually reach count REACH_W times
    R = reachable_optimal()
    ri = [k for k, b in enumerate(pos) if b in R]
    print("positions", len(pos), "reachable under optimal O", len(ri), flush=True)
    idx = np.array(list(range(len(pos))) + ri * (REACH_W - 1))
    Xw, yw, tw = X[idx], y[idx], teacher[idx]
    best = None
    for seed in range(seeds):
        layers = bnn.train(Xw, yw, hidden=(hidden,), seed=seed, epochs=300, bs=64, lr=0.01, cosine=True,
                           teacher_logits=tw, T=1.0, alpha=0.0, ft_epochs=200, n_cls=9)
        S = bnn.int_scores(X, layers)
        agree = sum(choose(S[k].tolist(), pos[k]) in opt[k] for k in range(len(pos)))
        ragree = sum(choose(S[k].tolist(), pos[k]) in opt[k] for k in ri)
        print("seed", seed, "agreement", agree, "/", len(pos), "reachable", ragree, "/", len(ri), flush=True)
        if best is None or (ragree, agree) > best[0]:
            best = ((ragree, agree), seed, layers)
    (ragree, agree), seed, layers = best
    model = to_gm1(layers)
    goldens, mism = [], 0
    S = bnn.int_scores(X, layers)
    for k, b in enumerate(pos):
        inp = gm1ref.pack_bits(bits(b))
        s, _ = gm1ref.evaluate(model, inp)
        mism += s != S[k].tolist()
        goldens.append({"in": inp.hex(), "scores": s, "move": choose(s, b), "optimal": opt[k]})
    assert mism == 0, mism
    losses = x_win_lines(model)
    dst = out or os.path.abspath(os.path.join(HERE, "..", "..", "models", "tictactoe"))
    os.makedirs(dst, exist_ok=True)
    open(os.path.join(dst, "ttt.gm1"), "wb").write(model)
    sha = hashlib.sha256(model).hexdigest()
    json.dump({"hidden": hidden, "seed": seed, "positions": len(pos), "agreement": agree,
               "reachable": len(ri), "reachable_agreement": ragree, "reach_weight": REACH_W,
               "x_win_lines": losses, "sha256": sha, "vectors": goldens},
              open(os.path.join(dst, "golden.json"), "w"))
    print("best seed", seed, "agreement %d/%d (%.2f%%)" % (agree, len(pos), 100.0 * agree / len(pos)),
          "| X winning lines vs model:", losses, "| bytes", len(model), "| sha", sha)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 128, int(sys.argv[2]) if len(sys.argv) > 2 else 3,
         sys.argv[3] if len(sys.argv) > 3 else None)
