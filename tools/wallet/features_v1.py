"""Wallet-guard feature extractor v1 -- the canonical spec (Gno port: gno/walletguard/features.gno).

Every feature is an exact integer rule over state the vault realm holds itself. No oracles.

Inputs to one decision
  hist      : the vault's retained outgoing transfers, oldest first, at most HIST_CAP (=64) entries.
              each = (amount_ugnot, to, height, unix_time)        (all ints >= 0, to = address string)
  created_h : block height the vault was created
  A         : amount of the transfer being checked (ugnot), precondition 0 < A <= B
  to        : recipient address
  B         : vault balance right now (ugnot), B > 0
  now_h     : current block height
  now_t     : current block time (unix seconds), >= every hist time

All arithmetic is non-negative int64 with floor division. Amounts are capped at 1e15 ugnot
(total GNOT supply order), so the largest product (M*1000, mean*1000, B0*100) stays < 2^63.
"""

HIST_CAP = 64
N_FEATURES = 64
MAX_AMOUNT = 10**15

FEATURE_DOC = [
    # (index range, rule)
    ("0-6",   "r = A*100/B;  r >= 10, 25, 50, 75, 90, 95, 99"),
    ("7",     "A == B (exact full sweep)"),
    ("8-11",  "A >= 1e6, 1e7, 1e8, 1e9 ugnot (1 / 10 / 100 / 1000 GNOT)"),
    ("12",    "A % 1_000_000 == 0 (whole-GNOT amount)"),
    ("13-16", "N = len(hist);  N >= 1, 3, 10, 30"),
    ("17-19", "age = now_h - created_h;  age >= 1000, 10000, 100000 blocks"),
    ("20-24", "N>0 and A*100 >= M*k, M = max past amount, k = 100,150,200,400,1000"),
    ("25-29", "N>0 and A*100 >= mean*k, mean = sum/N (floor), k = 50,100,200,500,1000"),
    ("30-32", "c = past transfers to `to`;  c >= 1, 2, 5"),
    ("33-34", "N>0 and c*100 >= N*k, k = 20, 50 (recipient's share of history)"),
    ("35-37", "n10m = #hist with now_t - t < 600;   n10m >= 1, 2, 4"),
    ("38-40", "n1h  = #hist with now_t - t < 3600;  n1h  >= 1, 3, 6"),
    ("41-42", "n24h = #hist with now_t - t < 86400; n24h >= 3, 10"),
    ("43-45", "N>0 and d = now_t - t_last;  d < 60, d < 600, d < 3600"),
    ("46-48", "dist24 = #distinct recipients in last 24h incl. `to`;  >= 2, 3, 5"),
    ("49-51", "new24 = #of those whose first retained transfer is within 24h (or is `to` with c==0); >= 1, 2, 4"),
    ("52-55", "S24 = sum amounts last 24h, B0 = B + S24;  (S24 + A)*100 >= B0*k, k = 25,50,75,90"),
    ("56-59", "N>=5, h = (now_t/3600)%24, cnt = #hist whose hour is within 1 of h (circular);"
              "  cnt*100 < N*35, < N*20, < N*10, cnt == 0"),
    ("60",    "c>0 and A*100 >= Mr*200, Mr = max past amount to `to`"),
    ("61",    "c == 0 and r >= 50 (big transfer to never-seen address)"),
    ("62",    "c == 0 and N >= 5 (established vault paying a never-seen address)"),
    ("63",    "c > 0 and now_t - first_t(to) < 86400 (recipient first seen in the last 24h)"),
]


def extract(hist, created_h, A, to, B, now_h, now_t):
    assert 0 < A <= B <= MAX_AMOUNT
    hist = hist[-HIST_CAP:]
    f = [0] * N_FEATURES
    N = len(hist)

    r = A * 100 // B
    for i, k in enumerate((10, 25, 50, 75, 90, 95, 99)):
        f[0 + i] = int(r >= k)
    f[7] = int(A == B)
    for i, k in enumerate((10**6, 10**7, 10**8, 10**9)):
        f[8 + i] = int(A >= k)
    f[12] = int(A % 1_000_000 == 0)
    for i, k in enumerate((1, 3, 10, 30)):
        f[13 + i] = int(N >= k)
    age = now_h - created_h
    for i, k in enumerate((1000, 10000, 100000)):
        f[17 + i] = int(age >= k)

    if N > 0:
        M = max(a for a, _, _, _ in hist)
        mean = sum(a for a, _, _, _ in hist) // N
        for i, k in enumerate((100, 150, 200, 400, 1000)):
            f[20 + i] = int(A * 100 >= M * k)
        for i, k in enumerate((50, 100, 200, 500, 1000)):
            f[25 + i] = int(A * 100 >= mean * k)

    c = 0
    Mr = 0
    first_to = -1
    for a, t_to, _, t in hist:
        if t_to == to:
            c += 1
            if a > Mr:
                Mr = a
            if first_to < 0:
                first_to = t
    for i, k in enumerate((1, 2, 5)):
        f[30 + i] = int(c >= k)
    if N > 0:
        f[33] = int(c * 100 >= N * 20)
        f[34] = int(c * 100 >= N * 50)

    n10m = sum(1 for _, _, _, t in hist if now_t - t < 600)
    n1h = sum(1 for _, _, _, t in hist if now_t - t < 3600)
    n24h = sum(1 for _, _, _, t in hist if now_t - t < 86400)
    for i, k in enumerate((1, 2, 4)):
        f[35 + i] = int(n10m >= k)
    for i, k in enumerate((1, 3, 6)):
        f[38 + i] = int(n1h >= k)
    f[41] = int(n24h >= 3)
    f[42] = int(n24h >= 10)
    if N > 0:
        d = now_t - hist[-1][3]
        f[43] = int(d < 60)
        f[44] = int(d < 600)
        f[45] = int(d < 3600)

    # distinct recipients in the 24h window (plus `to`) and how many are new
    win = []
    for _, t_to, _, t in hist:
        if now_t - t < 86400 and t_to not in win:
            win.append(t_to)
    if to not in win:
        win.append(to)
    new24 = 0
    for x in win:
        fx = -1
        for _, t_to, _, t in hist:
            if t_to == x:
                fx = t
                break
        if fx < 0 or now_t - fx < 86400:
            new24 += 1
    for i, k in enumerate((2, 3, 5)):
        f[46 + i] = int(len(win) >= k)
    for i, k in enumerate((1, 2, 4)):
        f[49 + i] = int(new24 >= k)

    S24 = sum(a for a, _, _, t in hist if now_t - t < 86400)
    B0 = B + S24
    for i, k in enumerate((25, 50, 75, 90)):
        f[52 + i] = int((S24 + A) * 100 >= B0 * k)

    if N >= 5:
        h = (now_t // 3600) % 24
        cnt = 0
        for _, _, _, t in hist:
            dh = abs((t // 3600) % 24 - h)
            if 24 - dh < dh:
                dh = 24 - dh
            if dh <= 1:
                cnt += 1
        f[56] = int(cnt * 100 < N * 35)
        f[57] = int(cnt * 100 < N * 20)
        f[58] = int(cnt * 100 < N * 10)
        f[59] = int(cnt == 0)

    f[60] = int(c > 0 and A * 100 >= Mr * 200)
    f[61] = int(c == 0 and r >= 50)
    f[62] = int(c == 0 and N >= 5)
    f[63] = int(c > 0 and now_t - first_to < 86400)
    return f


def pack(bits):
    """bit i -> byte i//8, position i%8 (LSB-first), per INTERFACES-v0."""
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)
