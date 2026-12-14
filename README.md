# XORealm: verifiable on-chain AI for gno.land

XORealm runs trained neural networks **inside gno.land realms**. Every prediction is computed by
the chain, metered in gas, and replayable by anyone with a free read-only query.

- **The engine** (`gno.land/p/<addr>/xorealm/gm`) evaluates binary neural networks: each neuron
  is XOR + bit count + threshold, all integers, so every node gets the identical answer.
- **The registry** (`r/.../xorealm/registry`) stores models on-chain, pinned by SHA-256. Anyone
  uploads a model, gets an ID, and any realm can call it.
- **Demo 1, digits** (`r/.../xorealm/digits`): draw a digit on a web page; a 784-256-10 net in
  the realm reads it (13.9M gas per prediction, 96.2% on MNIST).
- **Demo 2, the vault** (`r/.../xorealm/vault`): an agent can spend from a vault only inside
  limits the owner sets. Inside those limits, an on-chain wallet net sorts each payment into
  ALLOW (paid), REVIEW (held for the owner) or BLOCK (refused), with a receipt that explains why.

Built on [gno.land](https://gno.land). This is the "AI agents bounded by user-set limits" idea
from [gnolang/gno#5661](https://github.com/gnolang/gno/issues/5661), with a model in the loop.

## Try it in three minutes

**Live on Onyx testnet (onyx-1):** [digits](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/digits) · [registry](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/registry) · [vault](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/vault) · [a vault receipt](https://onyx.testnets.gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/vault:vault/1/receipt/2). Mainnet links follow.

1. **Draw a digit:** open `web/index.html` (or the hosted page), draw, press *Read it on-chain*.
   The page sends one free `vm/qeval` query and shows the realm's ten scores.
2. **Replay any result yourself:**
   ```
   gnokey query vm/qeval -remote https://rpc.onyx.testnets.gno.land:443 \
     -data 'gno.land/r/<addr>/xorealm/digits.Classify("<196 hex chars>")'
   ```
3. **Read a vault receipt:** open `/r/<addr>/xorealm/vault:vault/<id>/receipt/<n>` on gnoweb. It
   shows the verdict, the model scores, the features that were on, what would change the verdict
   (measured by re-running the model), and the two replay queries.

## How it works

**Engine.** A GM1 model is a stack of bit layers. A neuron with weights `w` and threshold `thr`
computes `agree = nIn - popcount(w XOR x)`; hidden layers output `agree >= thr`, the final layer
outputs scores `agree - thr`, and the class is the lowest index holding the highest score. `Parse`
checks every structural rule before allocating anything, then lays the model out as one
`[]uint64`. Wide layers are evaluated 64 neurons at a time with a generated bit-sliced adder tree
(`count64.gno`): measured 2.9x to 3.8x cheaper than a loop per neuron.

**Registry.** `Begin(name, bytes, sha256)` → `Append(chunk)` × N → `Finish`. Finish re-hashes the
received bytes, rejects any mismatch, validates the model, and freezes it. Reads (`Eval`, `Info`,
`Verify`, `Raw`, `ByHash`) are free queries.

**Vault.** The owner sets a per-payment cap, a rolling 24-hour cap, a lifetime cap (kept across
agents), a daily cap for recipients they have not confirmed, a daily recipient count, and an
agent lease. The agent's `Propose` checks every limit, then computes 64 features from the vault's
own state (history, balance, timing, confirmed recipients, weekly totals, owner activity), runs the
pinned wallet net and applies a cautious policy (ties go to REVIEW or BLOCK; ALLOW needs a clear lead). `Approve` re-checks every limit. Two BLOCK
verdicts freeze the vault; `Withdraw` always works for the owner.

## Is it real?

Every claim maps to evidence you can re-run: [docs/CLAIMS.md](docs/CLAIMS.md). Highlights:

| | |
|---|---|
| Gno == Python | 1,556 model goldens, 1,000 random nets, 2,565 vault decisions made through the realm |
| Tests that bite | 75 mutants across engine, registry, digits and vault, every one caught |
| Gas | [docs/GAS.md](docs/GAS.md): eval-only and full-transaction figures, labelled |
| Limits | [docs/THREAT-MODEL.md](docs/THREAT-MODEL.md): the caps are the guarantee; the model triages and explains |

## Scope

- The caps bound what any agent can move. The model sorts payments inside the caps and explains
  each one; a patient attacker who mimics normal payments stays within the caps, by design.
- The wallet model is trained on synthetic data. Its accuracy (91.3% test, 87.2% on a shifted set)
  measures how well it learns the generator.
- The model is public, which is what makes every decision replayable.

## Repository

```
gno/p/xorealm/gm/        engine: Parse, Eval, Hash (no state)
gno/r/xorealm/registry/  hash-pinned models, chunked upload, free Eval
gno/r/xorealm/digits/    Classify (free), Record (receipt), Render (SVG of the input)
gno/r/xorealm/vault/     limits, triage, receipts, dashboard
tools/                   Python reference, generators, mutation runner, uploader, scenario
web/                     the draw-a-digit page
docs/                    CLAIMS, GAS, THREAT-MODEL, FEATURES, CODEMAP
models/                  the digit and wallet nets with their goldens
```

Run everything locally: see `.github/workflows/ci.yml` (gno test, Python tests, random nets,
vault simulation, gas budgets, encoder parity, wording check).

## Credits

Built on [gno.land](https://gno.land) and its standard packages: `p/nt/avl`, `p/nt/mux`,
`p/nt/seqid`, `p/nt/svg`, `p/nt/mdalert`, `p/nt/markdown/sanitize`, `p/nt/uassert`,
`p/nt/urequire`, `p/nt/testutils`. The user-call deposit guard follows the pattern in
`r/demo/defi/atomicswap`. MNIST is by LeCun, Cortes and Burges.
