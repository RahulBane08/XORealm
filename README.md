# XORealm: AI guards for anything on gno.land that moves money

**A guard library, like OpenZeppelin for AI: any DeFi protocol or game plugs in a trained model that
can only make its rules stricter, never looser.** Protocols bring their models to a Model Hub, prove
them on shared benchmarks, and switch them in with public notice. Every decision is computed by the
chain and replayable by anyone for free.

- **The guard library** (`p/<addr>/xorealm/guard`): drop-in pieces for a realm that pays out.
  - a **breaker** that pauses outflows when too much leaves in a window or a price moves too far;
  - a **hold queue** for payments a human should look at, with expiry;
  - a **tighten-only model hook**: the model can move ALLOW to REVIEW or BLOCK, never back;
  - a **shadow model** scored on every decision next to the live one, never acting;
  - a **timelocked model switch**: a new model goes live only after a notice period;
  - **presets** for lending, perps and swaps.
- **The Model Hub** (`r/<addr>/xorealm/hub`): publish a model with a listing and on-chain test cases;
  anyone runs its `SelfTest`, scores it against a shared **benchmark**, and calls it in a few lines.
  Every model is pinned by SHA-256; a creator can set a per-call fee.
- **The engine** (`p/<addr>/xorealm/gm`) runs any published model: binary neural networks where
  each neuron is XOR + bit count + threshold, all integers, so every node gets the identical answer.
- **Four example apps**, each reading its model from the Hub:
  - **Lending pool** (`apps/lending`): borrows go through the lending preset, the breaker and a
    timelocked model; a simulated price crash trips the breaker and the receipt says why.
  - **Agent vault** (`apps/vault`): an agent spends only inside owner-set caps; a wallet net sorts
    each payment into ALLOW, REVIEW (held for the owner) or BLOCK, with a receipt.
  - **Tic-tac-toe** (`apps/tictactoe`): play X against an 18-1024-9 net. It never loses (checked
    against every possible X move sequence).
  - **Digits** (`apps/digits`): draw a digit; a 784-1024-1024-10 net reads it (98.34% on MNIST).

## The model lifecycle

| Step | What happens on-chain | Where |
|---|---|---|
| Publish | upload re-hashed and frozen; listing, test cases | `hub.Begin/Append/Finish`, `SetListing`, `AddTest` |
| Prove | anyone runs `SelfTest`; anyone posts a sealed benchmark and scores any model on it | `hub.SelfTest`, `PostBenchmark`, `Seal`, `Score`, `:bench/<id>` |
| Shadow | a candidate is scored on every decision and stored, never acting | `guard.GateShadow`, `ShadowTally` |
| Switch with notice | the new model goes live only `Delay` blocks after it is proposed; the realm announces it | `guard.Switch`; `apps/lending.ProposeModel` |
| Operate | the rules, then the model, which can only tighten | `guard.Gate`, the presets, the breaker |
| Earn | each call counted; optional per-call fee bound to the call | `hub.Use`, `SetFee` |
| Improve | a new version links to the one it supersedes | `SetListing(..., supersedes)` |

The lending demo wires the switch, the hook, the breaker and the hold queue together; the shadow
model is in the library and tested, not yet wired into a demo.

## Try it

**Live on gno.land mainnet (gnoland-1), release `v1`:**
[Model Hub](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub) ·
[benchmark leaderboard](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub:bench/1) ·
[digits model](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub:model/3) ·
[lending pool](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/lending) ·
[vault receipt](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/vault:vault/2/receipt/2) ·
[tic-tac-toe game](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/tictactoe:game/1) ·
[digits](https://gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/apps/digits).
Every step of the mainnet run, with transaction hashes: [docs/evidence-mainnet-v1.json](docs/evidence-mainnet-v1.json).

**Also on Onyx testnet (onyx-1), release `v2c`:**
[Model Hub](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/hub) ·
[benchmark leaderboard](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/hub:bench/1) ·
[digits model](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/hub:model/3) ·
[lending pool](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/lending) ·
[vault receipt](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/vault:vault/1/receipt/2) ·
[tic-tac-toe game](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/tictactoe:game/1) ·
[digits](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v2c/apps/digits).
Every step of the live run, with transaction hashes: [docs/evidence-onyx-v2.json](docs/evidence-onyx-v2.json).
Mainnet links follow.

1. **Watch the breaker work:** open the lending pool; its receipts show a borrow refused with
   "breaker: paused (breaker: price move over the window limit)" after a 30% simulated crash.
2. **Check a model yourself:**
   ```
   gnokey query vm/qeval -remote https://rpc.gno.land:443 \
     -data 'gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/v1/hub.SelfTest(3, 0, 3)'
   ```
3. **Play tic-tac-toe:** `NewGame()`, then `Move(game, cell)`; the AI answers in the same transaction.
4. **Use the web app:** https://xorealm.vercel.app (Hub, lending, vault, tic-tac-toe, draw a digit; every answer is a live mainnet query). The source is `web/`.

## Guard a protocol in a few lines

```go
import (
	"gno.land/p/<addr>/xorealm/guard"
	"gno.land/r/<addr>/xorealm/hub"
)

var (
	breaker = guard.NewBreaker(3600, 300, 50_000_000, 2000) // 1 h window, 50 GNOT/h, 20% price move
	lend    = guard.NewLending(breaker, 20_000_000, 8000, 9000)
	sw      = guard.NewSwitch(guard.ModelRef{}, 100)      // model changes wait 100 blocks
)

func judge(amount, borrowed, supplied, t, h int64, feat string) int {
	sw.Apply(h)
	rule, _ := lend.Borrow(amount, borrowed, supplied, t) // caps, liquidity, utilisation, breaker
	m := sw.Current(h)
	var model guard.Model
	if m.ID != 0 {
		model = func(f string) []int { s, _ := hub.EvalBytes(m.ID, f); return s }
	}
	_, _, final := guard.Gate(rule, model, feat, nil) // the model can only tighten
	return final
}
```

The full version, with holds, receipts and events: [`apps/lending`](gno/r/xorealm/apps/lending/lending.gno).
APIs: [docs/GUARD.md](docs/GUARD.md), [docs/HUB.md](docs/HUB.md).

## How it works

**Engine.** A GM1 model is a stack of bit layers. A neuron with weights `w` and threshold `thr`
computes `agree = nIn - popcount(w XOR x)`; hidden layers output `agree >= thr`, the final layer
outputs scores `agree - thr`, and the class is the lowest index holding the highest score. Wide
layers are evaluated 64 neurons at a time with a generated bit-sliced adder tree (`count64.gno`);
loading a model transposes weights 64x64 bits at a time.

**Hub.** Upload re-hashes the received bytes, rejects any mismatch, validates the model and freezes
it. `SelfTest` runs the creator's cases; a sealed benchmark runs anyone's cases, in batches, and
ranks finished runs. `Use` counts each call and binds any fee to that call.

**Guard.** The rule verdict comes from hard limits the model never sees past: caps, liquidity,
utilisation, the breaker's window. `Gate` then lets a model raise that verdict, never lower it; a
model that misbehaves (wrong output size) counts as REVIEW. Flows that must always go through
(repay, deposit, closing, liquidation) are never refused by the breaker.

## Is it real?

Every claim maps to evidence you can re-run: [docs/CLAIMS.md](docs/CLAIMS.md).

| | |
|---|---|
| Gno == Python | 3,909 model goldens (all 2,097 tic-tac-toe positions, 256 digit images for the 1024 net), 1,000 random nets, 2,565 vault decisions made through the realm |
| Tests that bite | 465 mutants across the engine, guard, Hub and apps, every one caught |
| Reviewed | one outside review round per new package (guard v2, benchmarks, lending): 18 findings, 16 fixed with tests ([build notes](docs/CLAIMS.md)) |
| Live | [docs/evidence-mainnet-v1.json](docs/evidence-mainnet-v1.json): 48 steps on gno.land mainnet, 0 errors, each with its transaction hash; [docs/evidence-onyx-v2.json](docs/evidence-onyx-v2.json): 46 steps on Onyx |
| Gas | [docs/GAS.md](docs/GAS.md) · Limits: [docs/THREAT-MODEL.md](docs/THREAT-MODEL.md) |

## Scope

- The rules bound what anyone can move. A model triages inside them; a patient attacker who mimics
  normal behaviour stays within the rules, by design.
- The lending pool is a demo: its collateral token has no value, its price is set by a council
  (a simulated oracle), and there is no liquidation. So only the council supplies ugnot, and the
  demo script withdraws that supply when it is done.
- The wallet model is trained on synthetic data (91.3% test, 87.2% on a shifted set).
- Models and benchmark cases are public, which is what makes every decision replayable; a
  benchmark score is evidence on known cases, not a held-out result.

## Repository

```
gno/p/xorealm/gm/              engine: Parse, Eval, Hash (no state)
gno/p/xorealm/guard/           breaker, hold queue, tighten-only Gate, shadow, timelocked switch, presets,
                               wallet limits + features + policy, replay
gno/r/xorealm/hub/             Model Hub: upload, listings, test cases, benchmarks, Use + fees
gno/r/xorealm/apps/lending/    lending pool demo on guard v2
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
