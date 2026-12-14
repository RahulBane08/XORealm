# XORealm: a marketplace for on-chain AI models on gno.land

**Publish an AI model once and any gno.land app can use it, verifiably.** Trained models, not
hand-written rules. We built a wallet, a game and a vision demo on it to show how.

- **The Model Hub** (`r/<addr>/xorealm/hub`): publish a model with a title, a task tag, its input
  format, output labels and on-chain test cases. Anyone can browse it, run its `SelfTest`, call it
  from their realm and see how often it is used. Every model is pinned by SHA-256; a creator can
  set a per-call fee.
- **The engine** (`p/<addr>/xorealm/gm`) runs any published model: binary neural networks where
  each neuron is XOR + bit count + threshold, all integers, so every node gets the identical answer.
- **The guard** (`p/<addr>/xorealm/guard`): ready-made "AI with limits" for anything that pays out.
  Hard caps decide what is possible; a model triages what is left.
- **Three example apps**, each short, each reading its model from the Hub:
  - **Agent vault** (`apps/vault`): an agent spends only inside owner-set caps; a wallet net sorts
    each payment into ALLOW, REVIEW (held for the owner) or BLOCK, with a receipt.
  - **Tic-tac-toe** (`apps/tictactoe`): play X against an 18-1024-9 net. It never loses (checked
    against every possible X move sequence).
  - **Digits** (`apps/digits`): draw a digit; a 784-512-10 net reads it (97.45% on MNIST).

Every decision is computed by the chain, metered in gas, and replayable by anyone with a free
read-only query.

## Try it

**Live on Onyx testnet (onyx-1):**
[Model Hub](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub) ·
[a model page](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub:model/2) ·
[tic-tac-toe game](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/tictactoe:game/1) ·
[vault receipt](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/vault:vault/1/receipt/2) ·
[digits](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/digits).
Mainnet links follow.

1. **Browse the Hub** and open a model: its listing, hash, test cases, uses and fee.
2. **Check a model's claimed accuracy yourself:**
   ```
   gnokey query vm/qeval -remote https://rpc.onyx.testnets.gno.land:443 \
     -data 'gno.land/r/<addr>/xorealm/hub.SelfTest(2, 0, 32)'
   ```
3. **Play tic-tac-toe:** `NewGame()`, then `Move(game, cell)`; the AI answers in the same transaction.
4. **Draw a digit:** open `web/index.html`, draw, press *Read it on-chain*.

## Build on XORealm in 10 lines

```go
import "gno.land/r/<addr>/xorealm/hub"

const modelSha = "9f481f4914b14e93501f674327fc148f299e220737d54e56506197fe2d5514d9"

func Ask(cur realm, inputHex string) int {
	id := hub.ByHash(modelSha) // pin by hash, not by ID
	if id == 0 {
		panic("model not on the hub")
	}
	_, class := hub.Use(cross(cur), id, inputHex, 0) // counted on the hub; hub.EvalHexScores is a free read
	return class
}
```

To publish: `Begin(name, bytes, sha256)` → `Append(chunk)` × N → `Finish`, then `SetListing`,
`AddTest` and optionally `SetFee`. API: [docs/HUB.md](docs/HUB.md).

## How it works

**Engine.** A GM1 model is a stack of bit layers. A neuron with weights `w` and threshold `thr`
computes `agree = nIn - popcount(w XOR x)`; hidden layers output `agree >= thr`, the final layer
outputs scores `agree - thr`, and the class is the lowest index holding the highest score. Wide
layers are evaluated 64 neurons at a time with a generated bit-sliced adder tree (`count64.gno`).

**Hub.** Upload re-hashes the received bytes, rejects any mismatch, validates the model and freezes
it. Listings are capped and editable; `supersedes` links versions into a chain. `SelfTest` runs the
creator's test cases through the engine. `Use` counts each call and binds any fee to that call: a
user sends exactly the fee, a realm pays from credit deposited for it.

**Guard.** Limits (per payment, rolling 24 hours, lifetime, distinct recipients, 32 payments per
day, a separate cap for unconfirmed recipients), 64 features computed from the wallet's own state,
and a cautious policy (ties go to REVIEW or BLOCK; ALLOW needs a clear lead; a lookalike recipient
is never ALLOWed). The model is injected, so any realm can plug in any Hub model. API:
[docs/GUARD.md](docs/GUARD.md).

## Is it real?

Every claim maps to evidence you can re-run: [docs/CLAIMS.md](docs/CLAIMS.md).

| | |
|---|---|
| Gno == Python | 3,909 model goldens (all 2,097 tic-tac-toe positions), 1,000 random nets, 2,565 vault decisions made through the realm |
| Tests that bite | 184 mutants across engine, Hub, guard, registry and the apps, every one caught |
| Live | [docs/evidence-onyx-hub.json](docs/evidence-onyx-hub.json): every step of the Onyx scenario with its transaction hash |
| Gas | [docs/GAS.md](docs/GAS.md) · Limits: [docs/THREAT-MODEL.md](docs/THREAT-MODEL.md) |

## Scope

- The caps bound what any agent can move. The model sorts payments inside the caps and explains
  each one; a patient attacker who mimics normal payments stays within the caps, by design.
- The wallet model is trained on synthetic data (91.3% test, 87.2% on a shifted set).
- Models are public, which is what makes every decision replayable. A fee pays for counted use;
  the free reads stay open.

## Repository

```
gno/p/xorealm/gm/              engine: Parse, Eval, Hash (no state)
gno/p/xorealm/guard/           limits, wallet features, triage policy, replay
gno/r/xorealm/hub/             Model Hub: upload, listings, test cases, Use + fees
gno/r/xorealm/apps/vault/      agent vault on guard + Hub
gno/r/xorealm/apps/tictactoe/  tic-tac-toe vs the Hub's game model
gno/r/xorealm/apps/digits/     digit reader on the Hub's vision model
gno/r/xorealm/registry, digits/  the 14 Dec versions, still live
tools/                         Python reference, trainers, generators, mutation runner, deploy, publish, scenario
web/                           the draw-a-digit page
docs/                          HUB, GUARD, CLAIMS, GAS, THREAT-MODEL, FEATURES, CODEMAP
models/                        the wallet, tic-tac-toe and digit nets with their goldens
```

Run everything locally: see `.github/workflows/ci.yml` (gno test, Python tests, random nets,
vault simulation, gas budgets, encoder parity, wording check).

## Credits

Built on [gno.land](https://gno.land) and its standard packages: `p/nt/avl`, `p/nt/mux`,
`p/nt/seqid`, `p/nt/svg`, `p/nt/mdalert`, `p/nt/markdown/sanitize`, `p/nt/uassert`,
`p/nt/urequire`, `p/nt/testutils`. The user-call deposit guard follows the pattern in
`r/demo/defi/atomicswap`. MNIST is by LeCun, Cortes and Burges.
