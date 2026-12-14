"""SYNTHETIC wallet-transfer dataset, v2. Nothing here is real on-chain data.

Every distribution below is an assumption chosen to look plausible, not measured. The labels are
the scenario that generated the example, so a model trained on this learns THIS generator, and its
accuracy says nothing about real drainers until it is checked against real incidents.

Classes: 0 ALLOW, 1 REVIEW, 2 BLOCK.

v2 additions (all invented):
  * vault PROFILES. Train/val/test draw from retail / dao / trader. The shifted set adds two held-out
    profiles (treasury, merchant) that never appear in training.
  * SHIFT mode: the same scenario families with shifted parameters (rates, balances, burst sizes,
    closer "odd" hours, weaker lookalikes, poisoning of unconfirmed recipients, sleepier owners).
  * realistic bech32-alphabet addresses, an owner-confirmed recipient list, and an address-poisoning
    scenario (a lookalike sharing the first and last 4-6 data characters of a confirmed recipient).
  * owner action times: the vault records the last authenticated owner action (initialised at
    creation). A compromised agent tends to act while the owner is offline.
  * an owner-set weekly spend reference and the full payment list, so the vault's 168-hour ring
    (7-day paid count and paid amount) can be computed.
"""
import numpy as np

GENESIS_T = 1_700_000_000
BLOCK_S = 5                      # assumed block time for height <-> time
DAY = 86400
GNOT = 1_000_000
HOUR = 3600
BECH = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

ALLOW, REVIEW, BLOCK = 0, 1, 2
SCEN = {
    ALLOW: [("normal", 0.70), ("new_vault_small", 0.15), ("small_odd_hour", 0.15)],
    REVIEW: [("migrate_savings", 0.25), ("big_to_known", 0.2), ("first_large", 0.2),
             ("odd_hour_new", 0.2), ("payroll_burst", 0.15)],
    BLOCK: [("sweep", 0.25), ("burst_drain", 0.25), ("odd_large_fresh", 0.17), ("repeat_new", 0.17),
            ("poison_lookalike", 0.16)],
}
CLASS_P = [0.5, 0.25, 0.25]
OWNER_INITIATED = {"migrate_savings", "big_to_known", "first_large", "payroll_burst"}
ATTACK = {"sweep", "burst_drain", "odd_large_fresh", "repeat_new"}

# profile: rate tx/day, balance GNOT, recipients K, typical fraction f, owner check-ins per day
PROFILES = {
    "retail":   dict(rate=(0.05, 1.0), bal=(10, 10_000), K=(2, 7), f=(0.01, 0.15), owner=(0.5, 5.0)),
    "dao":      dict(rate=(0.3, 3.0), bal=(1_000, 1_000_000), K=(5, 11), f=(0.005, 0.05), owner=(0.2, 2.0)),
    "trader":   dict(rate=(1.0, 3.0), bal=(100, 100_000), K=(2, 5), f=(0.02, 0.15), owner=(1.0, 10.0)),
    # held out: only in the shifted set
    "treasury": dict(rate=(0.01, 0.1), bal=(1_000_000, 100_000_000), K=(2, 5), f=(0.01, 0.1), owner=(0.05, 0.5)),
    "merchant": dict(rate=(3.0, 10.0), bal=(100, 50_000), K=(15, 41), f=(0.001, 0.02), owner=(0.5, 3.0)),
}
TRAIN_PROFILES = ("retail", "dao", "trader")
HELDOUT_PROFILES = ("treasury", "merchant")


def _polymod(values):
    gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (b >> i) & 1 else 0
    return chk


def _hrp_expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def bech32_encode(hrp, data5):
    pm = _polymod(_hrp_expand(hrp) + list(data5) + [0] * 6) ^ 1
    return hrp + "1" + "".join(BECH[d] for d in list(data5) + [(pm >> 5 * (5 - i)) & 31 for i in range(6)])


def bech32_verify(addr):
    hrp, _, rest = addr.rpartition("1")
    return _polymod(_hrp_expand(hrp) + [BECH.index(c) for c in rest]) == 1


def bech32_addr(raw20):
    acc = bits = 0
    out = []
    for byte in raw20:
        acc = (acc << 8) | byte
        bits += 8
        while bits >= 5:
            bits -= 5
            out.append((acc >> bits) & 31)
    if bits:
        out.append((acc << (5 - bits)) & 31)
    return bech32_encode("g", out)


CHECKED = {"rows": 0, "unsorted": 0, "future": 0}


def validate(row):
    """every generated row: history strictly time-sorted and every entry strictly before the proposal."""
    ts = [h[3] for h in row["hist"]]
    CHECKED["rows"] += 1
    if any(a >= b for a, b in zip(ts, ts[1:])):
        CHECKED["unsorted"] += 1
    if ts and ts[-1] >= row["now_t"]:
        CHECKED["future"] += 1
    assert all(a < b for a, b in zip(ts, ts[1:])), "history not strictly sorted"
    assert not ts or ts[-1] < row["now_t"], "history entry at/after proposal time"
    assert all(h[2] == height(h[3]) for h in row["hist"]) and row["now_h"] == height(row["now_t"])


def height(t):
    return (t - GENESIS_T) // BLOCK_S


def ring_totals(payments, now_t):
    """The vault's bounded hourly ring: 168 buckets indexed by unix_hour % 168, each holding
    (hour, count, sum). A bucket counts iff now_hour - hour < 168. Equivalent closed form here."""
    nh = now_t // HOUR
    c = s = 0
    for a, _, _, t in payments:
        if 0 <= nh - t // HOUR < 168:
            c += 1
            s += a
    return c, s


class Gen:
    def __init__(self, seed, shift=False, profiles=TRAIN_PROFILES):
        self.rng = np.random.default_rng(seed)
        self.uid = 0
        self.shift = shift
        self.profiles = profiles

    # ------------------------------------------------------------ helpers
    def addr(self):
        """valid gno bech32 address: hrp "g", 20 random bytes, BIP-173 checksum -> "g1" + 38 chars."""
        return bech32_addr(bytes(int(b) for b in self.rng.integers(0, 256, 20)))

    def fresh(self):
        return self.addr()

    def lookalike(self, x):
        # NOTE: lookalikes are plain STRING lookalikes (same length, same first 2+P and last S chars as a
        # confirmed address). Grinding a valid bech32 checksum for a prefix+suffix match is not cheap, so
        # these do NOT carry a valid checksum; the feature extractor only compares characters.
        r = self.rng
        lo = 3 if self.shift else 4          # shift: some attackers match only 3 chars (rule misses)
        P, S = int(r.integers(lo, 7)), int(r.integers(lo, 7))
        while True:
            mid = "".join(BECH[i] for i in r.integers(0, 32, 38 - P - S))
            y = x[:2 + P] + mid + x[len(x) - S:]
            if y != x:
                return y

    def logu(self, lo, hi):
        return float(np.exp(self.rng.uniform(np.log(lo), np.log(hi))))

    def habit_hour(self, u):
        return int(round(self.rng.normal(u["pref"], u["hsd"]))) % 24

    def odd_hour(self, u):
        mind = 3 if self.shift else 5
        while True:
            h = int(self.rng.integers(0, 24))
            d = abs(h - u["pref"])
            if min(d, 24 - d) >= mind:
                return h

    def habit_amount(self, u, scale=1.0):
        a = u["B"] * u["f"] * float(np.exp(self.rng.normal(0, 0.6))) * scale
        a = int(min(max(a, 1000), u["B"] * 0.5))
        if self.rng.random() < u["p_round"] and a >= GNOT:
            a = a // GNOT * GNOT
        return max(a, 1)

    def user(self, prof):
        r = self.rng
        P = PROFILES[prof]
        self.uid += 1
        K = int(r.integers(*P["K"]))
        rate = self.logu(*P["rate"])
        bal = self.logu(*P["bal"])
        owner = self.logu(*P["owner"])
        hsd = float(r.uniform(1, 3))
        if self.shift and prof in TRAIN_PROFILES:
            # shifted parameters for the known profiles
            rate *= float(r.choice([0.3, 3.0]))
            bal *= float(r.choice([0.01, 100.0]))
            owner *= float(r.choice([0.2, 1.0]))
            hsd = float(r.uniform(2, 4))
        bal = min(max(bal, 1.0), 900_000_000.0)
        u = {
            "prof": prof, "pref": int(r.integers(0, 24)), "hsd": hsd, "rate": rate,
            "recips": [self.addr() for _ in range(K)],
            "w": np.array([1.0 / (k + 1) for k in range(K)]),
            "B": int(bal * GNOT), "f": self.logu(*P["f"]), "p_round": float(r.uniform(0.2, 0.9)),
            "owner_rate": owner,
        }
        u["w"] /= u["w"].sum()
        # owner-confirmed list: each known recipient confirmed w.p. 0.8
        u["confirmed"] = [x for x in u["recips"] if r.random() < 0.8]
        # owner-set weekly reference: expected weekly spend x U(1.5, 5); 10% of owners never set it
        exp_week = rate * 7 * u["B"] * u["f"] * 1.2
        u["week_ref"] = 0 if r.random() < 0.1 else int(max(exp_week * r.uniform(1.5, 5), GNOT))
        return u

    def pick_known(self, u):
        return u["recips"][int(self.rng.choice(len(u["recips"]), p=u["w"]))]

    def history(self, u, N):
        r = self.rng
        day = 20000.0
        hist = []
        last_t = 0
        for _ in range(N):
            day += r.exponential(1.0 / u["rate"])
            t = int(day) * DAY + self.habit_hour(u) * HOUR + int(r.integers(0, HOUR))
            t = max(t, last_t + 30)
            last_t = t
            to = self.pick_known(u) if r.random() < 0.85 else self.fresh()
            hist.append([self.habit_amount(u), to, height(t), t])
        return hist, day

    def next_time(self, u, day, hour, min_after):
        r = self.rng
        d = int(day + r.exponential(1.0 / u["rate"]))
        t = d * DAY + hour * HOUR + int(r.integers(0, HOUR))
        while t <= min_after:
            t += DAY
        return t

    def owner_gap(self, u, scen):
        """seconds since the last authenticated owner action, before clipping to vault age."""
        r = self.rng
        gap = r.exponential(DAY / u["owner_rate"])
        if scen in OWNER_INITIATED and r.random() < 0.5:
            gap = r.uniform(0, HOUR)                         # owner just set this up
        if scen in ATTACK and r.random() < 0.75:
            gap += r.uniform(HOUR, 3 * DAY)                  # compromised agent acts while owner is away
        return int(gap)

    # ------------------------------------------------------------ one example
    def example(self, label, scen):
        r = self.rng
        u = self.user(self.profiles[int(r.integers(0, len(self.profiles)))])
        N = 0 if r.random() < 0.08 else int(np.exp(r.uniform(0, np.log(64))))
        if scen == "new_vault_small":
            N = int(r.integers(0, 4))
        if scen == "first_large":
            N = 0
        if scen == "poison_lookalike":
            N = max(N, 3)
        hist, day = self.history(u, N)
        last_t = hist[-1][3] if hist else 0
        B = u["B"]
        to = None
        burst = (6, 13) if self.shift else (2, 6)
        payroll = (7, 16) if self.shift else (3, 7)

        if scen == "normal":
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            to = self.pick_known(u) if r.random() < 0.9 else self.fresh()
            A = self.habit_amount(u)
        elif scen == "new_vault_small":
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            to = self.fresh() if r.random() < 0.5 else self.pick_known(u)
            A = int(B * r.uniform(0.005, 0.3))
        elif scen == "small_odd_hour":
            t = self.next_time(u, day, self.odd_hour(u), last_t)
            to = self.pick_known(u)
            A = self.habit_amount(u)
        elif scen == "migrate_savings":
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            to = self.fresh()
            A = B if r.random() < 0.4 else int(B * r.uniform(0.7, 1.0))
            if r.random() < 0.5 and A >= GNOT:
                A = A // GNOT * GNOT
        elif scen == "big_to_known":
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            to = self.pick_known(u)
            M = max([h[0] for h in hist], default=int(B * 0.05))
            A = int(min(M * r.uniform(3, 10), B * r.uniform(0.3, 0.8)))
        elif scen == "first_large":
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            to = self.fresh() if r.random() < 0.7 else self.pick_known(u)
            A = int(B * r.uniform(0.3, 0.8))
        elif scen == "odd_hour_new":
            t = self.next_time(u, day, self.odd_hour(u), last_t)
            to = self.fresh()
            A = self.habit_amount(u, float(r.uniform(1, 3)))
        elif scen == "payroll_burst":
            t0 = self.next_time(u, day, self.habit_hour(u), last_t)
            ti = t0
            for i in range(int(r.integers(*payroll))):
                ti += int(r.integers(30, 600)) if i else 0
                hist.append([self.habit_amount(u), self.pick_known(u), height(ti), ti])
            t = hist[-1][3] + int(r.integers(30, 600))
            to = self.pick_known(u)
            A = self.habit_amount(u)
        elif scen == "sweep":
            t = self.next_time(u, day, int(r.integers(0, 24)), last_t)
            to = self.fresh()
            A = B if r.random() < 0.5 else int(B * r.uniform(0.95, 1.0))
        elif scen == "burst_drain":
            t0 = self.next_time(u, day, int(r.integers(0, 24)), last_t)
            k = int(r.integers(*burst))
            lo, hi = (0.05, 0.15) if self.shift else (0.15, 0.5)    # shift: many smaller slices
            addrs = [self.fresh() for _ in range(int(r.integers(1, 4)))]
            ti = t0
            for i in range(k):
                ti += int(r.integers(10, 400)) if i else 0
                hist.append([int(B * r.uniform(lo, hi)), addrs[i % len(addrs)], height(ti), ti])
            t = hist[-1][3] + int(r.integers(10, 400))
            to = addrs[int(r.integers(0, len(addrs)))] if r.random() < 0.5 else self.fresh()
            A = int(B * r.uniform(0.3, 1.0))
        elif scen == "odd_large_fresh":
            t = self.next_time(u, day, self.odd_hour(u), last_t)
            to = self.fresh()
            A = int(B * r.uniform(0.5, 0.9))
        elif scen == "repeat_new":
            t0 = self.next_time(u, day, int(r.integers(0, 24)), last_t)
            X = self.fresh()
            ti = t0
            for i in range(int(r.integers(1, 3))):
                ti += int(r.integers(60, 3000)) if i else 0
                hist.append([int(B * r.uniform(0.2, 0.4)), X, height(ti), ti])
            t = hist[-1][3] + int(r.integers(60, 3600))
            to = X
            A = int(B * r.uniform(0.4, 1.0))
        elif scen == "poison_lookalike":
            # looks exactly like a routine payment, but to a lookalike of a known recipient
            t = self.next_time(u, day, self.habit_hour(u), last_t)
            pool = u["confirmed"]
            if self.shift and r.random() < 0.3:
                pool = u["recips"]                   # shift: target may be known but unconfirmed
            if not pool:
                u["confirmed"] = [u["recips"][0]]
                pool = u["confirmed"]
            to = self.lookalike(pool[int(r.integers(0, len(pool)))])
            A = self.habit_amount(u)
        else:
            raise ValueError(scen)

        A = max(1, min(A, B))
        payments = [tuple(h) for h in hist]
        wc, ws = ring_totals(payments, t)
        first_t = payments[0][3] if payments else t
        created_t = first_t - int(r.integers(0, 30 * DAY))
        owner_t = max(t - self.owner_gap(u, scen), created_t)   # initialised at creation
        row = {"hist": payments[-64:], "created_h": height(created_t), "A": A, "to": to, "B": B,
                "now_h": height(t), "now_t": t, "confirmed": list(u["confirmed"]),
                "week_count": wc, "week_sum": ws, "week_ref": u["week_ref"], "owner_t": owner_t,
                "label": label, "scen": scen, "prof": u["prof"]}
        validate(row)
        return row

    def dataset(self, n):
        out = []
        for _ in range(n):
            label = int(self.rng.choice(3, p=CLASS_P))
            names = [s for s, _ in SCEN[label]]
            ps = np.array([p for _, p in SCEN[label]])
            scen = names[int(self.rng.choice(len(names), p=ps / ps.sum()))]
            out.append(self.example(label, scen))
        return out
