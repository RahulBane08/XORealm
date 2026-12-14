# DoraHacks submission text

Fill the bracketed links at deployment. Mainnet lines go at the very top of Details.

## Name
XORealm

## Short description (2 sentences)
XORealm runs trained neural networks inside gno.land realms: every prediction is computed by the
chain and replayable by anyone for free. Draw a digit and the chain reads it, or give an AI agent a
wallet whose payments are bounded by hard limits and triaged by an on-chain model.

## Details

```
Mainnet deployment link: [https://gno.land/r/<addr>/xorealm/digits]
Mainnet realm or package path: [gno.land/r/<addr>/xorealm/digits]
```
Other paths: `gno.land/p/<addr>/xorealm/gm` (engine), `gno.land/r/<addr>/xorealm/registry`,
`gno.land/r/<addr>/xorealm/vault`. Testnet: https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/digits, https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/registry, https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/vault. Repo: [github link]. Video: [link].

**What it is.** A small, exact neural-network engine for Gno. Models are binary neural networks:
each neuron is XOR, bit count and threshold, all integers, so every validator computes the same
answer. A registry stores models on-chain, pinned by SHA-256; anyone can upload one and any realm
can call it. Every result can be replayed with a free `vm/qeval` query.

**Demo 1: draw a digit.** A 784-256-10 net (27 KB, 96.2% on MNIST) reads your drawing inside the
realm, at 13.9M gas per prediction: the largest metered single-transaction classifier we found.
The web page sends one free query; receipts render the input as SVG with the replay command.

**Demo 2: an AI-triaged vault for agents.** The owner sets hard limits: per payment, rolling 24
hours, lifetime (kept across agents), unconfirmed recipients, recipients per day, and an agent
lease. Inside those limits, a wallet net reads 64 features of the vault's own history and sorts
each payment: ALLOW pays, REVIEW holds it for the owner, BLOCK refuses it. Each receipt shows the
scores, the features that fired, and what would change the verdict, measured by re-running the
model. The caps bound the loss; the model triages and explains. This follows the gno.land team's
"AI agents with user-set limits" direction (gnolang/gno#5661).

**How we checked it.** Gno == Python on 1,556 model goldens, 1,000 random nets and 2,565 vault
decisions made through the realm; 75 mutants across the four packages, all caught; gas budgets in
CI. Every claim maps to a re-runnable check in docs/CLAIMS.md.

**Scope.** The wallet model is trained on synthetic data, and a patient attacker who mimics normal
payments stays within the caps; that is why the caps are the guarantee (docs/THREAT-MODEL.md).

Built on gno.land.

## Tags
AI, Gno, Smart Contracts, dApps, Platform technology
