# Gas

Every number here comes from a recorded command. Labels matter:

- **eval-only**: the gas of `Model.Eval` alone, measured in `gno test` as
  (N evals − the same setup with no eval) / N. No transaction overhead.
- **full tx**: a whole MsgCall on a live chain (signature, model load, eval, storage).
- **first call**: the first transaction that touches a stored model also pays
  the object-load cost of reading it.

Toolchain: gno built from tag `chain/onyx` (5cdbc25), the code line onyx-1 runs.

## Engine (`p/citadel/gm`), eval-only, `gno test`

| Model | Shape | GM1 bytes | Eval-only gas | Budget (CI) |
|---|---|---|---|---|
| wallet net | 64-64-3 | 689 | 309,792 | 350,000 |
| digit net | 784-256-10 | 27,495 | 13,934,419 | 15,000,000 |

Command: `python3 -I tools/gas_gm.py` (log: `build/logs/p1-gas.log`, 14 Dec 2026).
CI fails when a budget is exceeded.

## Live chain

Filled in from `tools/scenario.py` runs (P7): full tx and first-call figures
for onyx-1, then gnoland-1.
