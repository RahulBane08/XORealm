# DoraHacks submission text

Fill the bracketed links at deployment. Mainnet lines go at the very top of Details.

## Name
XORealm

## Short description (2 sentences)
XORealm is a marketplace for on-chain AI models on gno.land: publish a trained model once and any
realm can use it, verifiably. We built a wallet, a game and a vision demo on it to show how.

## Details

```
Mainnet deployment link: [https://gno.land/r/<addr>/xorealm/hub]
Mainnet realm or package path: [gno.land/r/<addr>/xorealm/hub]
```
Other paths: `gno.land/p/<addr>/xorealm/gm` (engine), `gno.land/p/<addr>/xorealm/guard`,
`gno.land/r/<addr>/xorealm/apps/vault`, `.../apps/tictactoe`, `.../apps/digits`.
Testnet (onyx-1): https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub,
https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/tictactoe:game/1,
https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/vault:vault/1/receipt/2.
Repo: [github link]. Video: [link].

**What it is.** A Model Hub for gno.land. A creator publishes a trained model with a title, a task
tag, its input format, output labels and test cases stored on-chain. Anyone can browse it, run its
`SelfTest` to check the claimed accuracy, and call it from their own realm in a few lines. Every
model is pinned by SHA-256, every call is counted, and a creator can set a per-call fee that is
bound to the call. Models run on a small exact engine: binary neural networks where each neuron is
XOR, bit count and threshold, all integers, so every validator computes the same answer. Every
result can be replayed with a free `vm/qeval` query.

**Three example apps, each reading its model from the Hub.**
- *Agent vault:* an AI agent spends only inside owner-set hard limits (per payment, rolling 24
  hours, lifetime, unconfirmed recipients, recipients per day, an agent lease). Inside them, a wallet
  net sorts each payment into ALLOW, REVIEW (held for the owner) or BLOCK, with a receipt showing the
  scores, the features that fired and what would change the verdict. The limits and policy are a
  reusable package (`guard`) any payout realm can use. This follows the gno.land team's "AI agents
  with user-set limits" direction (gnolang/gno#5661).
- *Tic-tac-toe:* play X against an 18-1024-9 net. Trained on every position labelled by minimax, it
  never loses: checked against every possible X move sequence. The AI moves in the same transaction.
- *Digits:* draw a digit on a web page; a 784-512-10 net (97.45% on MNIST) reads it in the realm.

**How we checked it.** Gno == Python on 3,909 model goldens (including all 2,097 tic-tac-toe
positions), 1,000 random nets and 2,565 vault decisions made through the realm; 184 mutants across
the engine, Hub, guard and apps, all caught; one review round per new package with every finding
fixed; the whole scenario run live on Onyx with transaction hashes. Every claim maps to a
re-runnable check in docs/CLAIMS.md.

**Scope.** The wallet model is trained on synthetic data, and a patient attacker who mimics normal
payments stays within the caps; that is why the caps are the guarantee (docs/THREAT-MODEL.md).

Built on gno.land.

## Tags
AI, Gno, Smart Contracts, dApps, Platform technology
