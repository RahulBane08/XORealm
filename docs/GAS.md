# Gas

Every number here comes from a recorded command. Labels matter:

- **eval-only**: the gas of `Model.Eval` alone, measured in `gno test` as
  (N evals − the same setup with no eval) / N. No transaction overhead.
- **full tx**: a whole MsgCall on a live chain (signature, model load, eval, storage).
- **cold call**: the earliest transaction that touches a stored model also pays
  the object-load cost of reading it.

Toolchain: gno v1.8.1 (8107b12); every gno test figure here was identical on the earlier `chain/onyx` build (5cdbc25).

## Engine (`p/xorealm/gm`), eval-only, `gno test`

| Model | Shape | GM1 bytes | Eval-only gas | Budget (CI) |
|---|---|---|---|---|
| wallet net | 64-64-3 | 689 | 309,792 | 350,000 |
| digit net | 784-256-10 | 27,495 | 13,934,419 | 15,000,000 |

Command: `python3 -I tools/gas_gm.py` (log: `build/logs/p1-gas.log`, 14 Dec 2026).
CI fails when a budget is exceeded.

## Registry storage, `gno test -print-runtime-metrics`

| Step | Realm storage growth | Deposit at 100 ugnot/byte |
|---|---|---|
| Deploy-time state + wallet net (689 B) uploaded | +115,482 B | 11.5 GNOT |
| Digit net (27,495 B) uploaded | +177,724 B | 17.8 GNOT |

The fast layout stores each model as one `[]uint64`, which keeps eval gas low;
each stored word carries per-element encoding, so storage is several times the
GM1 size. Log: `build/logs/p2-storage.log`. Live figures follow from the deploy.

## Live chain: full transactions

Measured with `tools/scenario.py` and `tools/upload.py` on a local gnodev node built from the
same `chain/onyx` code (gas reported by the node for the whole MsgCall; 14 Dec 2026). Onyx and
mainnet figures are added after deployment.

| Call | Full-tx gas | Storage growth |
|---|---|---|
| registry `Begin` (cold) | 7.2M - 7.7M | |
| registry `Append` (16 KB chunk) | 6.2M | |
| registry `Finish`, wallet net (689 B) | 24.2M | +10,220 B |
| registry `Finish`, digit net (27,495 B) | 625.8M | +141,944 B |
| digits `Record` (eval + receipt) | 29.8M | |
| vault `Create` | 12.2M - 12.7M | |
| vault `Deposit` | 6.4M - 6.7M | |
| vault `Propose` (features, 2 model runs incl. the counterfactual, payment) | 26.3M - 27.6M | |
| vault `Approve` | 21.9M | |
| digits `Classify`, vault `Preview`/`Replay`, registry `Eval` | free (`vm/qeval`) | none |

Onyx testnet (onyx-1), 14 Dec 2026, same calls via `tools/scenario.py` (evidence: `build/evidence-onyx.json`):

| Call | Full-tx gas on Onyx |
|---|---|
| addpkg gm / registry / digits / vault | 29.2M / 20.9M / 11.5M / 57.3M |
| registry `Finish`, digit net | 626.1M (+141,944 B storage) |
| registry `Finish`, wallet net | 24.2M (+10,220 B) |
| digits `Record` | 29.8M |
| vault `Propose` ALLOW / REVIEW | 27.9M / 26.4M |
| vault `Approve` | 21.8M |

Logs: `build/logs/scenario-local.log`, `build/logs/upload-local-*.log`, `build/evidence-local.json`.

Onyx testnet, 15 Dec 2026: the Hub and the apps (`tools/deploy.py`, `tools/scenario.py`; evidence: `docs/evidence-onyx-hub.json`):

| Call | Full-tx gas on Onyx |
|---|---|
| addpkg guard / hub / apps/vault / apps/tictactoe / apps/digits | 21.2M / 37.7M / 45.7M / 16.1M / 11.9M |
| hub `Finish`, wallet / tic-tac-toe / digit-512 net | 23.2M (+8,344 B) / 217.4M (+58,754 B) / 1,247.2M (+280,226 B) |
| hub `AddTest`, wallet / tic-tac-toe / digit-512 | 7.9M - 8.8M / 14.4M - 14.9M / 44.3M - 44.8M |
| apps/digits `Record` (512 net, counted hub `Use`) | 49.6M |
| apps/vault `Propose` ALLOW / REVIEW | 32.3M / 31.3M |
| apps/vault `Approve` | 22.4M |
| apps/tictactoe `NewGame` / `Move` (X + the AI's reply) | 7.1M / 19.5M - 20.7M |

Realm-level deltas from `gno test` probes: one tic-tac-toe `Move` 6,065,105 gas (`TestGasMove` - `TestGasMoveBase`); one digits `Record` with the 512 net 32,757,347 gas (`TestGasRecord` - `TestGasRecordBase`).
