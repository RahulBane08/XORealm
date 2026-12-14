"""General binary-net trainer for GM1 BIN layers: 64 -> H (-> H2) -> 3.

Hidden layers: z = x . sign(W) with x in {-1,+1}; batch-norm with a learned shift beta (gamma fixed at 1,
so the fold is a plain integer threshold); h = sign(z_hat + beta). Clipped STE (|a| <= 1, |W| <= 1).
Output layer: logits = s * (h . sign(Wo) - t). s is a fixed constant (spike recipe) or learned as
exp(log_s); a single positive scale shared by all classes leaves the argmax AND every score difference's
sign unchanged, so it maps to the integer export exactly (scores = agree - thr are just logits / s
before thr rounding).

Export (all integers):
  hidden j: bit = agree_j >= thr_j,  agree = (n_in + z)/2,  thr = ceil((n_in + mu - beta*sd)/2)
            (mu, sd = full-train statistics of the EXACT integer inputs to that layer, folded layer by layer)
  output c: score_c = agree_c - thr_c,  thr_c = round((n_hid + t_c)/2)
After folding, the output layer is fine-tuned on the exact integer hidden bits so train == deploy.
"""
import numpy as np


def sgn(a):
    return np.where(a >= 0, 1.0, -1.0)


class Adam:
    def __init__(self, params, lr):
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]
        self.t = 0
        self.lr = lr

    def step(self, params, grads, lr=None):
        lr = self.lr if lr is None else lr
        self.t += 1
        for i, (p, g) in enumerate(zip(params, grads)):
            self.m[i] = 0.9 * self.m[i] + 0.1 * g
            self.v[i] = 0.999 * self.v[i] + 0.001 * g * g
            mh = self.m[i] / (1 - 0.9 ** self.t)
            vh = self.v[i] / (1 - 0.999 ** self.t)
            p -= lr * mh / (np.sqrt(vh) + 1e-8)


def loss_grad(lg, Yhard, Q=None, T=1.0, alpha=1.0):
    """dL/dlogits. hard CE weighted alpha, plus (1-alpha) * T^2 * CE(teacher softmax(./T), student softmax(./T))."""
    z = lg - lg.max(1, keepdims=True)
    p = np.exp(z)
    p /= p.sum(1, keepdims=True)
    g = alpha * (p - Yhard)
    if Q is not None and alpha < 1:
        zt = lg / T
        zt -= zt.max(1, keepdims=True)
        pt = np.exp(zt)
        pt /= pt.sum(1, keepdims=True)
        g = g + (1 - alpha) * T * (pt - Q)
    return g / len(lg)


def soft_targets(teacher_logits, T):
    z = teacher_logits / T
    z = z - z.max(1, keepdims=True)
    q = np.exp(z)
    return q / q.sum(1, keepdims=True)


def train(Xtr, ytr, hidden=(64,), seed=0, epochs=60, bs=256, lr=0.01, cosine=False, s_out=0.15,
          learn_scale=False, teacher_logits=None, T=1.0, alpha=1.0, opt="adam", bop_tau=1e-6, bop_gamma=1e-3,
          ft_epochs=40, log=None, n_cls=3):
    rng = np.random.default_rng(seed)
    n_in = Xtr.shape[1]
    dims = [n_in] + list(hidden)
    Ws = [rng.normal(0, 0.1, (dims[i], dims[i + 1])) for i in range(len(hidden))]
    betas = [np.zeros(h) for h in hidden]
    Wo = rng.normal(0, 0.1, (dims[-1], n_cls))
    to = np.zeros(n_cls)
    log_s = np.array([np.log(s_out)])
    Xs = 2.0 * Xtr - 1
    Y = np.eye(n_cls)[ytr]
    Q = soft_targets(teacher_logits, T) if teacher_logits is not None else None
    bin_params = Ws + [Wo]
    real_params = betas + [to] + ([log_s] if learn_scale else [])
    adam = Adam((bin_params if opt == "adam" else []) + real_params, lr)
    mom = [np.zeros_like(w) for w in bin_params]
    steps_per = (len(Xs) + bs - 1) // bs
    total = epochs * steps_per
    step = 0
    for ep in range(epochs):
        idx = rng.permutation(len(Xs))
        for b in range(0, len(idx), bs):
            j = idx[b:b + bs]
            x = Xs[j]
            cache = []
            for W, beta in zip(Ws, betas):
                Wb = sgn(W)
                z = x @ Wb
                mu, sd = z.mean(0), np.sqrt(z.var(0) + 1e-5)
                xh = (z - mu) / sd
                a = xh + beta
                cache.append((x, Wb, xh, sd, a))
                x = sgn(a)
            Wob = sgn(Wo)
            z2 = x @ Wob
            s = float(np.exp(log_s[0]))
            lg = s * (z2 - to)
            dlg = loss_grad(lg, Y[j], None if Q is None else Q[j], T, alpha)
            dz2 = s * dlg
            g_to = -dz2.sum(0)
            g_ls = np.array([(dlg * (z2 - to)).sum() * s])
            g_Wo = x.T @ dz2
            dh = dz2 @ Wob.T
            g_Ws, g_betas = [None] * len(Ws), [None] * len(Ws)
            for li in range(len(Ws) - 1, -1, -1):
                xin, Wb, xh, sd, a = cache[li]
                da = dh * (np.abs(a) <= 1)
                g_betas[li] = da.sum(0)
                dz = (da - da.mean(0) - xh * (da * xh).mean(0)) / sd
                g_Ws[li] = xin.T @ dz
                dh = dz @ Wb.T
            g_bin = g_Ws + [g_Wo]
            g_real = g_betas + [g_to] + ([g_ls] if learn_scale else [])
            cur = lr * 0.5 * (1 + np.cos(np.pi * step / total)) if cosine else lr
            if opt == "adam":
                for k, W in enumerate(bin_params):
                    g_bin[k] = g_bin[k] * (np.abs(W) <= 1)
                adam.step(bin_params + real_params, g_bin + g_real, cur)
                for W in bin_params:
                    np.clip(W, -1, 1, out=W)
            else:  # Bop: flip a weight when its gradient momentum is large and pushes against its sign
                adam.step(real_params, g_real, cur)
                tau = bop_tau * (0.5 * (1 + np.cos(np.pi * step / total)) if cosine else 1.0)
                for k, W in enumerate(bin_params):
                    mom[k] = (1 - bop_gamma) * mom[k] + bop_gamma * g_bin[k]
                    flip = (np.abs(mom[k]) > tau) & (np.sign(mom[k]) == np.sign(W))
                    W[flip] = -W[flip]
            step += 1
        if log and (ep + 1) % max(1, epochs // 3) == 0:
            log("    epoch %d/%d" % (ep + 1, epochs))

    # ---- fold hidden layers sequentially with full-train statistics of the exact integer inputs
    layers = []
    H = Xtr.astype(np.int8)
    for W, beta in zip(Ws, betas):
        Wb = sgn(W)
        n = Wb.shape[0]
        z = (2.0 * H - 1) @ Wb
        mu, sd = z.mean(0), np.sqrt(z.var(0) + 1e-5)
        thr = np.ceil((n + mu - beta * sd) / 2 - 1e-9).astype(int)
        thr = np.clip(thr, -32768, 32767)
        layers.append((Wb.astype(np.int8), thr))
        H = hidden_forward(H, Wb, thr)
    # ---- fine-tune the output layer on exact hidden bits (same loss as training)
    Wo, to, log_s = finetune_out(H, ytr, Wo.copy(), to.copy(), log_s.copy(), learn_scale, Q, T, alpha, ft_epochs,
                                 bs, seed + 1)
    n_h = Wo.shape[0]
    thr_o = np.round((n_h + to) / 2).astype(int)
    layers.append((sgn(Wo).astype(np.int8), thr_o))
    return layers


def finetune_out(H, y, Wo, to, log_s, learn_scale, Q, T, alpha, epochs, bs, seed):
    rng = np.random.default_rng(seed)
    params = [Wo, to] + ([log_s] if learn_scale else [])
    adam = Adam(params, 0.005)
    Hs = 2.0 * H - 1
    Y = np.eye(Wo.shape[1])[y]
    for _ in range(epochs):
        idx = rng.permutation(len(Hs))
        for b in range(0, len(idx), bs):
            j = idx[b:b + bs]
            Wob = sgn(Wo)
            z2 = Hs[j] @ Wob
            s = float(np.exp(log_s[0]))
            dlg = loss_grad(s * (z2 - to), Y[j], None if Q is None else Q[j], T, alpha)
            dz2 = s * dlg
            g = [(Hs[j].T @ dz2) * (np.abs(Wo) <= 1), -dz2.sum(0)]
            if learn_scale:
                g.append(np.array([(dlg * (z2 - to)).sum() * s]))
            adam.step(params, g)
            np.clip(Wo, -1, 1, out=Wo)
    return Wo, to, log_s


def hidden_forward(H, Wb, thr):
    n = Wb.shape[0]
    agree = (n + (2.0 * H - 1) @ Wb) / 2
    return (agree >= thr).astype(np.int8)


def int_scores(X, layers):
    """exact integer inference: returns scores (agree - thr) of the output layer."""
    H = X.astype(np.int8)
    for Wb, thr in layers[:-1]:
        H = hidden_forward(H, Wb, thr)
    Wb, thr = layers[-1]
    n = Wb.shape[0]
    agree = ((n + (2.0 * H - 1) @ Wb) / 2).astype(np.int64)
    return agree - thr


def ensemble(nets):
    """sum of the scores of several 1-hidden-layer nets == ONE wider 1-hidden-layer net (exact)."""
    assert all(len(n) == 2 for n in nets)
    W1 = np.concatenate([n[0][0] for n in nets], 1)
    t1 = np.concatenate([n[0][1] for n in nets])
    W2 = np.concatenate([n[1][0] for n in nets], 0)
    t2 = np.sum([n[1][1] for n in nets], 0)
    return [(W1, t1), (W2, t2)]


def n_neurons(layers):
    return sum(len(t) for _, t in layers)
