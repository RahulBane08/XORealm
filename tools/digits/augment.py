"""numpy port of tools/encode_digit.encode + a browser-drawing augmenter for MNIST.

  python3 -I augment.py check [n]    prove encode_np == encode on n random canvases (+ mutation test)
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

INK, BOX, FRAME = 32, 20, 28
_W = (1 << np.arange(8)).astype(np.uint8)


def _enc(gray, ink=INK, bitthr=127, trunc=False, com_round=True):
    """gray: 2-D uint8/int array (ink high). Returns the 784 bits as uint8 0/1."""
    g = np.asarray(gray, dtype=np.int64)
    h, w = g.shape
    mask = g >= ink
    if not mask.any():
        return np.zeros(784, np.uint8)
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    side = int(max(x1 - x0, y1 - y0))
    sx0 = int(x0 - (side - (x1 - x0)) // 2)
    sy0 = int(y0 - (side - (y1 - y0)) // 2)
    pad = side + 2  # source squares reach at most side/2 outside the canvas
    # integral image over the zero-padded canvas; padded coordinate = canvas + pad
    P = np.zeros((h + 2 * pad, w + 2 * pad), np.int64)
    P[pad:pad + h, pad:pad + w] = g
    I = np.zeros((P.shape[0] + 1, P.shape[1] + 1), np.int64)
    I[1:, 1:] = P.cumsum(0).cumsum(1)
    u = np.arange(BOX)
    xa = sx0 + (u * side) // BOX
    xb = np.maximum(sx0 + ((u + 1) * side) // BOX, xa + 1)
    ya, yb = xa - sx0 + sy0, xb - sx0 + sy0  # same index math on y
    A, B, C, D = ya + pad, yb + pad, xa + pad, xb + pad
    s = I[np.ix_(B, D)] - I[np.ix_(A, D)] - I[np.ix_(B, C)] + I[np.ix_(A, C)]
    cnt = np.outer(yb - ya, xb - xa)
    box = s // cnt
    S = int(box.sum())
    dx = dy = 0
    if S > 0:
        Sx = int((box * (u + 4)[None, :]).sum())
        Sy = int((box * (u + 4)[:, None]).sum())
        if trunc:  # deliberately wrong: truncation toward zero
            dx = int(np.trunc((2 * (14 * S - Sx) + S) / (2 * S)))
            dy = int(np.trunc((2 * (14 * S - Sy) + S) / (2 * S)))
        else:
            dx = (2 * (14 * S - Sx) + S) // (2 * S)
            dy = (2 * (14 * S - Sy) + S) // (2 * S)
    img = np.zeros((FRAME, FRAME), np.int64)
    r0, c0 = 4 + dy, 4 + dx
    vr0, vr1 = max(0, -r0), min(BOX, FRAME - r0)
    vc0, vc1 = max(0, -c0), min(BOX, FRAME - c0)
    if vr0 < vr1 and vc0 < vc1:
        img[r0 + vr0:r0 + vr1, c0 + vc0:c0 + vc1] = box[vr0:vr1, vc0:vc1]
    return (img.reshape(-1) > bitthr).astype(np.uint8)


def encode_np(gray):
    return _enc(gray)


def pack(bits):
    """784 0/1 -> 98 bytes, LSB-first (same as gm1ref.pack_bits)."""
    return np.packbits(np.asarray(bits, np.uint8), bitorder='little').tobytes()


# ---------------------------------------------------------------- augmenter
def augment_batch(imgs, rng, canvas=112):
    """imgs: uint8 [N,28,28] MNIST. Returns uint8 [N,784] encode_np bits of browser-style canvases."""
    import torch
    import torch.nn.functional as F
    n = len(imgs)
    g = torch.Generator().manual_seed(int(rng.integers(1 << 31)))
    U = lambda lo, hi: torch.rand(n, generator=g) * (hi - lo) + lo
    x = torch.tensor(imgs, dtype=torch.float32).unsqueeze(1)
    x = F.interpolate(x, size=(canvas, canvas), mode='bilinear', align_corners=False)
    ang = U(-15, 15) * np.pi / 180
    sc = U(0.7, 1.1)
    tx, ty = U(-0.12, 0.12) * 2, U(-0.12, 0.12) * 2  # grid units (canvas = 2 wide)
    co, si = torch.cos(ang) / sc, torch.sin(ang) / sc
    theta = torch.stack([torch.stack([co, -si, tx], 1), torch.stack([si, co, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, mode='bilinear', padding_mode='zeros', align_corners=False)
    # stroke thickness at canvas scale: dilate (+) or erode (-) by 0..2 px
    th = torch.randint(-2, 3, (n,), generator=g)
    out = x.clone()
    for t in range(-2, 3):
        sel = (th == t).nonzero().flatten()
        if t == 0 or len(sel) == 0:
            continue
        k = 2 * abs(t) + 1
        y = x[sel]
        y = F.max_pool2d(y, k, 1, abs(t)) if t > 0 else -F.max_pool2d(-y, k, 1, abs(t))
        out[sel] = y
    # optional mild blur (3x3 box), p = 0.35
    bl = (torch.rand(n, generator=g) < 0.35).nonzero().flatten()
    if len(bl):
        out[bl] = F.avg_pool2d(out[bl], 3, 1, 1, count_include_pad=False)
    cv = out.clamp(0, 255).round().to(torch.uint8).squeeze(1).numpy()
    return np.stack([encode_np(c) for c in cv])


def plain_bits(imgs):
    return (np.asarray(imgs).reshape(len(imgs), 784) > 127).astype(np.uint8)


# ---------------------------------------------------------------- equality proof
def random_canvas(rng):
    h, w = int(rng.integers(40, 281)), int(rng.integers(40, 281))
    c = np.zeros((h, w), np.uint8)
    if rng.random() < 0.03:
        return c  # no ink
    yy, xx = np.mgrid[0:h, 0:w]
    for _ in range(int(rng.integers(1, 5))):
        if rng.random() < 0.6:  # stroke
            p0 = rng.random(2) * [w, h]
            p1 = rng.random(2) * [w, h]
            r = rng.uniform(1, max(2, min(h, w) / 8))
            v = int(rng.choice([255, int(rng.integers(20, 256))]))
            for t in np.linspace(0, 1, 40):
                cx, cy = p0 + t * (p1 - p0)
                c[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = np.maximum(
                    c[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r], v)
        else:  # soft blob (gradient hits many values incl. exactly 32 and 127/128)
            cx, cy = rng.random(2) * [w, h]
            r = rng.uniform(3, min(h, w) / 3)
            d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
            b = np.clip((1 - d) * rng.uniform(100, 400), 0, 255).astype(np.uint8)
            c = np.maximum(c, b)
    return c


def check(n=500, seed=1234):
    import encode_digit
    rng = np.random.default_rng(seed)
    cans = [random_canvas(rng) for _ in range(n)]
    ref = [encode_digit.encode(c.tolist()) for c in cans]
    sizes = sorted({c.shape for c in cans})
    ok = sum(pack(encode_np(c)) == r for c, r in zip(cans, ref))
    print(f'encode_np == encode: {ok}/{n} identical (canvas sizes {min(s[0] for s in sizes)}-{max(s[0] for s in sizes)} x '
          f'{min(s[1] for s in sizes)}-{max(s[1] for s in sizes)}, {sum(not c.any() for c in cans)} empty, '
          f'{sum(r != bytes(98) for r in ref)} non-empty)')
    for name, kw in [('ink 32->33', dict(ink=33)), ('bit >127 -> >128', dict(bitthr=128)),
                     ('COM floor -> trunc', dict(trunc=True))]:
        bad = sum(pack(_enc(c, **kw)) != r for c, r in zip(cans, ref))
        print(f'  mutant [{name}]: {bad}/{n} differ -> {"CAUGHT" if bad else "NOT CAUGHT"}')
    return ok == n


if __name__ == '__main__':
    if sys.argv[1:2] == ['check']:
        sys.exit(0 if check(int(sys.argv[2]) if len(sys.argv) > 2 else 500) else 1)
