# Wallet features v2 (64 bits)

The vault computes these bits from its own state only: the retained paid history (last 64
payments), the balance, the block time, the owner-confirmed recipients, the 168-hour payment
ring, the owner's weekly reference and the time of the owner's last action. No oracles.

Canonical spec: `tools/wallet/features.py`. Gno port: `gno/p/xorealm/guard/features.gno` (moved from the vault on 15 Dec, unchanged).
Parity: `tools/vault_sim.py` (Gno == Python on 2,565 proposals made through the realm).
Plain-word names shown on receipts: `gno/r/xorealm/apps/vault/names.gno`.

A = amount, B = balance, N = retained payments, M = largest past amount, c = past payments
to this recipient, times in seconds.

| Bits | Exact integer rule |
|---|---|
| 0-6 | r = A*100/B;  r >= 10, 25, 50, 75, 90, 95, 99 |
| 7 | A == B (exact full sweep) |
| 8-11 | N = len(hist);  N >= 1, 3, 10, 30 |
| 12-16 | N>0 and A*100 >= M*k, M = max past amount, k = 100,150,200,400,1000 |
| 17-21 | N>0 and A*100 >= mean*k, mean = sum/N (floor), k = 50,100,200,500,1000 |
| 22-24 | c = past transfers to `to`;  c >= 1, 2, 5 |
| 25-26 | N>0 and c*100 >= N*k, k = 20, 50 (recipient's share of history) |
| 27-29 | n10m = #hist with now_t - t < 600;   n10m >= 1, 2, 4 |
| 30-32 | n1h  = #hist with now_t - t < 3600;  n1h  >= 1, 3, 6 |
| 33-34 | n24h = #hist with now_t - t < 86400; n24h >= 3, 10 |
| 35-37 | N>0 and d = now_t - t_last;  d < 60, d < 600, d < 3600 |
| 38-40 | dist24 = #distinct recipients in last 24h incl. `to`;  >= 2, 3, 5 |
| 41-43 | new24 = #of those whose earliest retained transfer is within 24h (or is `to` with c==0); >= 1, 2, 4 |
| 44-47 | S24 = sum amounts last 24h, B0 = B + S24;  (S24 + A)*100 >= B0*k, k = 25,50,75,90 |
| 48-51 | N>=5, h = (now_t/3600)%24, cnt = #hist whose hour is within 1 of h (circular);  cnt*100 < N*35, < N*20, < N*10, cnt == 0 |
| 52 | c>0 and A*100 >= Mr*200, Mr = max past amount to `to` |
| 53 | c == 0 and r >= 50 (big transfer to never-seen address) |
| 54 | c == 0 and N >= 5 (established vault paying a never-seen address) |
| 55 | c > 0 and now_t - earliest_t(to) < 86400 (recipient seen for the earliest time in the last 24h) |
| 56 | near-match: `to` not in confirmed, and some confirmed y with len(y)==len(to), same leading 2+4 chars and same last 4 chars (address-poisoning lookalike) |
| 57-58 | wc = week_count (168h ring);  wc >= 8, 32 |
| 59-60 | W = week_ref > 0 and (min(week_sum,1e16) + A)*100 >= W*k, k = 50, 90 |
| 61-63 | g = now_t - owner_t (owner inactivity);  g >= 3600, 86400, 604800 |
