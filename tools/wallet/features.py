"""Wallet-guard feature extractor v2 -- the canonical spec (Gno port: gno/walletguard/features.gno).

Every feature is an exact integer rule over state the vault realm holds itself. No oracles.

Inputs to one decision
  hist       : the vault's retained outgoing transfers, oldest first, at most HIST_CAP (=64) entries.
               each = (amount_ugnot, to, height, unix_time)        (all ints >= 0, to = address string)
  A          : amount of the transfer being checked (ugnot), precondition 0 < A <= B
  to         : recipient address
  B          : vault balance right now (ugnot), B > 0
  now_t      : current block time (unix seconds), >= every hist time
  confirmed  : owner-confirmed recipient addresses (set by an authenticated owner call)
  week_count : paid transfers in the vault's 168-hour ring (bucket hour h counts iff now_hour - h < 168)
  week_sum   : paid amount in the same ring (ugnot)
  week_ref   : owner-set weekly spend reference (ugnot); 0 = unset -> velocity-amount bits stay 0
  owner_t    : unix time of the last authenticated owner action (initialised at vault creation)

All arithmetic is non-negative int64 with floor division. Amounts are capped at 1e15 ugnot; week_sum and
week_ref are clamped to 1e16 so (week_sum + A)*100 and week_ref*90 stay < 2^63.

v2 vs v1: dropped v1 bits 8-12 (absolute amount, round amount) and 17-19 (vault age); v1 bits 20-63
move down by 8 to 12-55; new bits 56-63.
"""
HIST_CAP = 64
N_FEATURES = 64
MAX_AMOUNT = 10**15
MAX_WEEK = 10**16
NEAR_PRE, NEAR_SUF = 4, 4   # lookalike: same first 4 data chars (after "g1") and same last 4 chars

FEATURE_DOC = [
    # (index range, rule)
    ("0-6",   "r = A*100/B;  r >= 10, 25, 50, 75, 90, 95, 99"),
    ("7",     "A == B (exact full sweep)"),
    ("8-11",  "N = len(hist);  N >= 1, 3, 10, 30"),
    ("12-16", "N>0 and A*100 >= M*k, M = max past amount, k = 100,150,200,400,1000"),
    ("17-21", "N>0 and A*100 >= mean*k, mean = sum/N (floor), k = 50,100,200,500,1000"),
    ("22-24", "c = past transfers to `to`;  c >= 1, 2, 5"),
    ("25-26", "N>0 and c*100 >= N*k, k = 20, 50 (recipient's share of history)"),
    ("27-29", "n10m = #hist with now_t - t < 600;   n10m >= 1, 2, 4"),
    ("30-32", "n1h  = #hist with now_t - t < 3600;  n1h  >= 1, 3, 6"),
    ("33-34", "n24h = #hist with now_t - t < 86400; n24h >= 3, 10"),
    ("35-37", "N>0 and d = now_t - t_last;  d < 60, d < 600, d < 3600"),
    ("38-40", "dist24 = #distinct recipients in last 24h incl. `to`;  >= 2, 3, 5"),
    ("41-43", "new24 = #of those whose first retained transfer is within 24h (or is `to` with c==0); >= 1, 2, 4"),
    ("44-47", "S24 = sum amounts last 24h, B0 = B + S24;  (S24 + A)*100 >= B0*k, k = 25,50,75,90"),
    ("48-51", "N>=5, h = (now_t/3600)%24, cnt = #hist whose hour is within 1 of h (circular);"
              "  cnt*100 < N*35, < N*20, < N*10, cnt == 0"),
    ("52",    "c>0 and A*100 >= Mr*200, Mr = max past amount to `to`"),
    ("53",    "c == 0 and r >= 50 (big transfer to never-seen address)"),
    ("54",    "c == 0 and N >= 5 (established vault paying a never-seen address)"),
    ("55",    "c > 0 and now_t - first_t(to) < 86400 (recipient first seen in the last 24h)"),
    ("56",    "near-match: `to` not in confirmed, and some confirmed y with len(y)==len(to), same first 2+4 "
              "chars and same last 4 chars (address-poisoning lookalike)"),
    ("57-58", "wc = week_count (168h ring);  wc >= 8, 32"),
    ("59-60", "W = week_ref > 0 and (min(week_sum,1e16) + A)*100 >= W*k, k = 50, 90"),
    ("61-63", "g = now_t - owner_t (owner inactivity);  g >= 3600, 86400, 604800"),
]


def near_match(to, confirmed):
    if to in confirmed:
        return 0
    p = 2 + NEAR_PRE
    for y in confirmed:
        if len(y) == len(to) and len(y) >= p + NEAR_SUF and y[:p] == to[:p] and y[-NEAR_SUF:] == to[-NEAR_SUF:]:
            return 1
    return 0


def extract(hist, A, to, B, now_t, confirmed, week_count, week_sum, week_ref, owner_t):
    assert 0 < A <= B <= MAX_AMOUNT
    hist = hist[-HIST_CAP:]
    f = [0] * N_FEATURES
    N = len(hist)

    r = A * 100 // B
    for i, k in enumerate((10, 25, 50, 75, 90, 95, 99)):
        f[0 + i] = int(r >= k)
    f[7] = int(A == B)
    for i, k in enumerate((1, 3, 10, 30)):
        f[8 + i] = int(N >= k)

    if N > 0:
        M = max(a for a, _, _, _ in hist)
        mean = sum(a for a, _, _, _ in hist) // N
        for i, k in enumerate((100, 150, 200, 400, 1000)):
            f[12 + i] = int(A * 100 >= M * k)
        for i, k in enumerate((50, 100, 200, 500, 1000)):
            f[17 + i] = int(A * 100 >= mean * k)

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
        f[22 + i] = int(c >= k)
    if N > 0:
        f[25] = int(c * 100 >= N * 20)
        f[26] = int(c * 100 >= N * 50)

    n10m = sum(1 for _, _, _, t in hist if now_t - t < 600)
    n1h = sum(1 for _, _, _, t in hist if now_t - t < 3600)
    n24h = sum(1 for _, _, _, t in hist if now_t - t < 86400)
    for i, k in enumerate((1, 2, 4)):
        f[27 + i] = int(n10m >= k)
    for i, k in enumerate((1, 3, 6)):
        f[30 + i] = int(n1h >= k)
    f[33] = int(n24h >= 3)
    f[34] = int(n24h >= 10)
    if N > 0:
        d = now_t - hist[-1][3]
        f[35] = int(d < 60)
        f[36] = int(d < 600)
        f[37] = int(d < 3600)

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
        f[38 + i] = int(len(win) >= k)
    for i, k in enumerate((1, 2, 4)):
        f[41 + i] = int(new24 >= k)

    S24 = sum(a for a, _, _, t in hist if now_t - t < 86400)
    B0 = B + S24
    for i, k in enumerate((25, 50, 75, 90)):
        f[44 + i] = int((S24 + A) * 100 >= B0 * k)

    if N >= 5:
        h = (now_t // 3600) % 24
        cnt = 0
        for _, _, _, t in hist:
            dh = abs((t // 3600) % 24 - h)
            if 24 - dh < dh:
                dh = 24 - dh
            if dh <= 1:
                cnt += 1
        f[48] = int(cnt * 100 < N * 35)
        f[49] = int(cnt * 100 < N * 20)
        f[50] = int(cnt * 100 < N * 10)
        f[51] = int(cnt == 0)

    f[52] = int(c > 0 and A * 100 >= Mr * 200)
    f[53] = int(c == 0 and r >= 50)
    f[54] = int(c == 0 and N >= 5)
    f[55] = int(c > 0 and now_t - first_to < 86400)

    f[56] = near_match(to, confirmed)
    f[57] = int(week_count >= 8)
    f[58] = int(week_count >= 32)
    W = min(week_ref, MAX_WEEK)
    if W > 0:
        ws = min(week_sum, MAX_WEEK)
        f[59] = int((ws + A) * 100 >= W * 50)
        f[60] = int((ws + A) * 100 >= W * 90)
    g = now_t - owner_t
    f[61] = int(g >= 3600)
    f[62] = int(g >= 86400)
    f[63] = int(g >= 604800)
    return f


def extract_ex(e):
    """convenience: features of one generator example dict"""
    return extract(e["hist"], e["A"], e["to"], e["B"], e["now_t"], e["confirmed"], e["week_count"],
                   e["week_sum"], e["week_ref"], e["owner_t"])


def pack(bits):
    """bit i -> byte i//8, position i%8 (LSB-first), per INTERFACES-v0."""
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)
