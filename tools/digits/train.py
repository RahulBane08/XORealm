"""Train BNNs on MNIST + browser-style augmented MNIST; export GM1 + goldens; evaluate with gm1ref.

  uv run -q --with numpy --with torch python3 -I tools/digits/train.py train   # both models
  uv run -q --with numpy --with torch python3 -I tools/digits/train.py eval    # baseline + new models, 3 sets
  ... train.py train 784-1024-1024-10                                          # one chosen shape
Recipe = spike/digits/train.py (sign STE BNN, Adam 3e-3, cosine, batch 128), fold() to integer thresholds.
"""
import gzip, hashlib, json, os, struct, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, 'out')
DATA = '/Users/router/work/router/prep/7-hackathons/2026-12-gnome-tavern/spike/digits/data'
sys.path[:0] = [HERE, os.path.join(REPO, 'tools')]
import augment, gm1ref, encode_digit  # noqa: E402

AUG_COPIES, EPOCHS = 3, 25
MODELS = {'digits-aug-784-256-10': [784, 256, 10], 'digits-aug-784-512-10': [784, 512, 10]}


def idx(path):
    raw = gzip.open(path, 'rb').read()
    nd = struct.unpack('>I', raw[:4])[0] & 0xff
    dims = struct.unpack('>' + 'I' * nd, raw[4:4 + 4 * nd])
    return np.frombuffer(raw, np.uint8, offset=4 + 4 * nd).reshape(dims)


def load_raw():
    f = lambda n: idx(os.path.join(DATA, n))
    return (f('train-images-idx3-ubyte.gz'), f('train-labels-idx1-ubyte.gz').astype(np.int64),
            f('t10k-images-idx3-ubyte.gz'), f('t10k-labels-idx1-ubyte.gz').astype(np.int64))


def aug_all(imgs, seed, chunk=2000):
    rng = np.random.default_rng(seed)
    return np.concatenate([augment.augment_batch(imgs[i:i + chunk], rng) for i in range(0, len(imgs), chunk)])


def train_set(Xtr_img, ytr):
    p = os.path.join(OUT, 'aug_train.npz')
    if os.path.exists(p):
        z = np.load(p)
        A = np.unpackbits(z['bits'], axis=-1, bitorder='little')[:, :784]
    else:
        t = time.time()
        A = np.concatenate([aug_all(Xtr_img, 100 + k) for k in range(AUG_COPIES)])
        np.savez_compressed(p, bits=np.packbits(A, axis=-1, bitorder='little'))
        print(f'augmented {len(A)} images in {time.time() - t:.0f}s')
    X = np.concatenate([augment.plain_bits(Xtr_img), A])
    y = np.concatenate([ytr] * (1 + AUG_COPIES))
    return X, y


# ---- model (identical to the spike) ----
class SignSTE(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x):
        ctx.save_for_backward(x)
        return torch.where(x >= 0, torch.ones_like(x), -torch.ones_like(x))

    @staticmethod
    def backward(ctx, g):
        (x,) = ctx.saved_tensors
        return g * (x.abs() <= 1).to(g.dtype)


sgn = SignSTE.apply


class BinLinear(nn.Module):
    def __init__(self, nin, nout):
        super().__init__()
        self.weight = nn.Parameter(torch.empty(nout, nin).uniform_(-1, 1) * 0.1)

    def forward(self, x):
        return F.linear(x, sgn(self.weight))


class BNN(nn.Module):
    def __init__(self, sizes):
        super().__init__()
        self.lin = nn.ModuleList(BinLinear(a, b) for a, b in zip(sizes[:-1], sizes[1:]))
        self.bn = nn.ModuleList(nn.BatchNorm1d(b) for b in sizes[1:-1])
        self.alpha = nn.Parameter(torch.tensor(1.0 / sizes[-2] ** 0.5 * 4))
        self.bias = nn.Parameter(torch.zeros(sizes[-1]))

    def forward(self, x):
        for L, bn in zip(self.lin[:-1], self.bn):
            x = sgn(bn(L(x)))
        return self.alpha.abs() * self.lin[-1](x) + self.bias


def train(sizes, Xb, y, epochs, seed=0):
    torch.manual_seed(seed)
    m = BNN(sizes)
    opt = torch.optim.Adam(m.parameters(), lr=3e-3)
    spe = len(Xb) // 128
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs * spe)
    X = torch.tensor(Xb, dtype=torch.float32) * 2 - 1
    y = torch.tensor(y)
    for ep in range(epochs):
        m.train()
        perm = torch.randperm(len(X))
        tot, t0 = 0.0, time.time()
        for i in range(0, len(X) - 127, 128):
            b = perm[i:i + 128]
            loss = F.cross_entropy(m(X[b]), y[b])
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
            with torch.no_grad():
                for L in m.lin:
                    L.weight.clamp_(-1, 1)
            tot += loss.item()
        print(f'  {sizes} epoch {ep + 1}/{epochs} loss {tot / spe:.4f} ({time.time() - t0:.1f}s)', flush=True)
    return m


def fold(m):
    m.eval()
    layers = []
    with torch.no_grad():
        for k, L in enumerate(m.lin):
            Wpm = torch.where(L.weight >= 0, 1, -1).numpy().astype(np.int64)
            n = Wpm.shape[1]
            if k < len(m.lin) - 1:
                bn = m.bn[k]
                g, be = bn.weight.numpy().astype(np.float64), bn.bias.numpy().astype(np.float64)
                mu, var = bn.running_mean.numpy().astype(np.float64), bn.running_var.numpy().astype(np.float64)
                sd = np.sqrt(var + bn.eps)
                thr = np.zeros(len(g), dtype=np.int64)
                for j in range(len(g)):
                    if g[j] == 0:
                        thr[j] = 0 if be[j] >= 0 else n + 1
                        continue
                    c = mu[j] - be[j] * sd[j] / g[j]
                    if g[j] > 0:
                        thr[j] = int(np.ceil((n + c) / 2))
                    else:
                        Wpm[j] = -Wpm[j]
                        thr[j] = int(np.ceil((n - c) / 2))
                    thr[j] = min(max(thr[j], 0), n + 1)
                layers.append(((Wpm > 0).astype(np.uint8), thr, 0))
            else:
                a = float(m.alpha.abs())
                b = m.bias.numpy().astype(np.float64)
                layers.append(((Wpm > 0).astype(np.uint8), np.round((n - b / a) / 2).astype(np.int64), 1))
    return layers


def int_infer(layers, Xbits):
    x = Xbits.astype(np.int64)
    for W, thr, mode in layers:
        n = W.shape[1]
        agree = ((2 * x - 1) @ (2 * W.astype(np.int64) - 1).T + n) // 2
        if mode == 0:
            x = (agree >= thr).astype(np.int64)
        else:
            return agree - thr


def build_gm1(layers):
    """Bytes via the repo's gm1ref.encode (weight neuron = int, bit j = input j)."""
    gl = []
    for W, thr, mode in layers:
        nin = W.shape[1]
        padded = np.zeros((W.shape[0], ((nin + 63) // 64) * 64), np.uint8)
        padded[:, :nin] = W
        wb = np.packbits(padded, axis=1, bitorder='little')
        gl.append((nin, mode, [(int(t), int.from_bytes(wb[j].tobytes(), 'little')) for j, t in enumerate(thr)]))
    return gm1ref.encode(784, gl)


def cmd_train():
    os.makedirs(OUT, exist_ok=True)
    Xtr, ytr, Xte, yte = load_raw()
    X, y = train_set(Xtr, ytr)
    print('train set', X.shape)
    Xte_b = augment.plain_bits(Xte)
    for name, sizes in MODELS.items():
        t0 = time.time()
        m = train(sizes, X, y, EPOCHS)
        tt = time.time() - t0
        layers = fold(m)
        sc = int_infer(layers, Xte_b)
        am = sc.argmax(1)
        gm = build_gm1(layers)
        # goldens: first 256 MNIST test images, plain encoding (same shape as models/digits/golden.json)
        gold = [{'i': i, 'label': int(yte[i]), 'input_hex': augment.pack(Xte_b[i]).hex(),
                 'scores': [int(v) for v in sc[i]], 'argmax': int(am[i])} for i in range(256)]
        ok = 0
        for g in gold:
            s, a = gm1ref.evaluate(gm, bytes.fromhex(g['input_hex']))
            ok += (s == g['scores'] and a == g['argmax'])
        print(f'{name}: gm1ref reproduces {ok}/256 goldens; plain test acc {(am == yte).mean():.4f}; train {tt:.0f}s')
        assert ok == 256
        sha = hashlib.sha256(gm).hexdigest()
        open(os.path.join(OUT, name + '.gm1'), 'wb').write(gm)
        json.dump({'model': name, 'sha256': sha, 'vectors': gold}, open(os.path.join(OUT, name + '_golden.json'), 'w'))
        json.dump({'name': name, 'sizes': sizes, 'epochs': EPOCHS, 'train_seconds': round(tt, 1),
                   'train_images': len(X), 'gm1_bytes': len(gm), 'sha256': sha},
                  open(os.path.join(OUT, name + '_summary.json'), 'w'), indent=1)


def canvas_from_runs(v):
    c = np.zeros((v['h'], v['w']), np.uint8)
    for y, x, n, val in v['runs']:
        c[y, x:x + n] = val
    return c


def acc_gm1ref(gm, bits, y):
    # parse once-per-call is what gm1ref.evaluate does; exact integer reference as requested
    return float(np.mean([gm1ref.evaluate(gm, augment.pack(b))[1] == t for b, t in zip(bits, y)]))


def cmd_eval():
    Xtr, ytr, Xte, yte = load_raw()
    plain = augment.plain_bits(Xte)
    augd = aug_all(Xte, seed=777)  # fixed-seed held-out augmentation of the test set
    vec = json.load(open(os.path.join(REPO, 'tools', 'digit_vectors.json')))['vectors']
    # vectors 0..11 are t10k images 0..11 upscaled; verify, then label them
    cv_bits, cv_y = [], []
    for k, v in enumerate(vec[:12]):
        c = canvas_from_runs(v)
        assert augment.pack(augment.encode_np(c)).hex() == v['hex'] == encode_digit.encode(c.tolist()).hex()
        cv_bits.append(augment.encode_np(c)); cv_y.append(int(yte[k]))
    models = [('baseline 256 (models/digits)', os.path.join(REPO, 'models/digits/digits-784-256-10.gm1'))] + \
             [(n, os.path.join(OUT, n + '.gm1')) for n in MODELS]
    print(f'(c) = first 12 digit_vectors canvases (= t10k[0:12]); {len(vec) - 12} synthetic shapes unlabelled')
    print(f'{"model":34s} {"(a) MNIST":>10s} {"(b) aug":>9s} {"(c) vec/12":>11s}  bytes  sha256')
    for name, p in models:
        gm = open(p, 'rb').read()
        a, b, c = acc_gm1ref(gm, plain, yte), acc_gm1ref(gm, augd, yte), acc_gm1ref(gm, cv_bits, cv_y)
        print(f'{name:34s} {a:10.4f} {b:9.4f} {c:11.4f}  {len(gm)}  {hashlib.sha256(gm).hexdigest()}', flush=True)


if __name__ == '__main__':
    if len(sys.argv) > 2:  # e.g. `train 784-1024-1024-10`: train/eval just these shapes
        MODELS = {'digits-aug-' + a: [int(v) for v in a.split('-')] for a in sys.argv[2:]}
    {'train': cmd_train, 'eval': cmd_eval}[sys.argv[1]]()
