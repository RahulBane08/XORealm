# DoraHacks submission text

Fill the bracketed links at deployment. Mainnet lines go at the very top of Details.

## Name
XORealm

## Short description (2 sentences)
XORealm is an AI guard library for gno.land, like OpenZeppelin for anything that moves money: a
protocol plugs in a trained model that can only make its rules stricter, never looser. Models live
on an on-chain Hub where anyone can prove them on shared benchmarks, and a protocol switches them in
only after public notice.

## Details

```
Mainnet deployment link: [https://gno.land/r/<addr>/xorealm/hub]
Mainnet realm or package path: [gno.land/r/<addr>/xorealm/hub]
```
Other paths: `gno.land/p/<addr>/xorealm/guard` (the library), `gno.land/p/<addr>/xorealm/gm`
(engine), `gno.land/r/<addr>/xorealm/apps/lending`, `.../apps/vault`, `.../apps/tictactoe`,
`.../apps/digits`.
Mainnet (gnoland-1, release v1): https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub, https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub:bench/1, https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/lending,
https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/vault:vault/2/receipt/2, https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/tictactoe:game/1.
Testnet (onyx-1, release v2c): https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/hub, https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/hub:bench/1, https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/lending,
https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/vault:vault/1/receipt/2, https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/tictactoe:game/1.
Repo: [github link]. Video: [link].

**What it is.** A guard library for gno.land realms that pay out, plus the Hub that supplies its
models. The library (`p/xorealm/guard`) gives any lending pool, perps market, swap or game: a
breaker that pauses outflows when too much leaves in a window or a price moves too far; a hold
queue for payments a human should check; a model hook that can only tighten (ALLOW to REVIEW or
BLOCK, never back); a shadow model scored on every decision without acting; a timelocked model
switch; and presets for lending, perps and swaps. Flows that must always go through (repay,
deposit, closing, liquidation) are never refused.

**The model lifecycle, all on-chain.** Publish a model to the Hub (pinned by SHA-256, with on-chain
test cases) -> prove it: anyone runs its `SelfTest` or scores it on a sealed shared benchmark with a
leaderboard -> shadow it next to the live model -> switch it in after a notice period the realm
announces -> operate: rules, then the model, which can only tighten -> earn per-call fees ->
improve with a version that supersedes it. Models run on a small exact engine: binary neural
networks (XOR, bit count, threshold; all integers), so every validator computes the same answer and
every decision replays with a free `vm/qeval` query.

**Four apps on it.**
- *Lending pool:* borrows go through the lending preset, the breaker and a timelocked model. On
  Onyx, a 30% simulated crash tripped the breaker; the next borrow was refused and its receipt says
  "breaker: paused (breaker: price move over the window limit)"; the council resumed and borrowing
  worked again.
- *Agent vault:* an AI agent spends only inside owner-set limits; a wallet net sorts each payment
  into ALLOW, REVIEW (held for the owner) or BLOCK, with a receipt. This follows the gno.land team's
  "AI agents with user-set limits" direction (gnolang/gno#5661).
- *Tic-tac-toe:* an 18-1024-9 net that never loses (checked against every possible X move
  sequence); it scored 8/8 on an on-chain benchmark of positions with a single optimal move.
- *Digits:* draw a digit; a 784-1024-1024-10 net (98.34% on MNIST, 243 KB) reads it in the realm.

**How we checked it.** Gno == Python on 3,909 model goldens (including all 2,097 tic-tac-toe
positions), 1,000 random nets and 2,565 vault decisions made through the realm; 465 mutants across
the engine, guard, Hub and apps, all caught; one outside review round per new package (18 findings,
16 fixed with tests); the whole scenario run live on gno.land mainnet, 48 steps and 0 errors, with transaction
hashes (docs/evidence-mainnet-v1.json; Onyx run: docs/evidence-onyx-v2.json). Every claim maps to a re-runnable check in docs/CLAIMS.md.

**Scope.** Rules bound what anyone can move; a model triages inside them, and a patient attacker
who mimics normal behaviour stays within the rules, by design (docs/THREAT-MODEL.md). The lending
pool is a demo (valueless collateral, council-set price, no liquidation), so only the council supplies. Benchmark cases are
public, so a score is evidence on known cases.

Built on gno.land.

## Tags
AI, DeFi, Gno, Smart Contracts, Security, Platform technology
