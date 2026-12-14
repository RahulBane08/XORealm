# Gas

Every number here comes from a recorded command. Labels matter:

- **eval-only**: the gas of `Model.Eval` alone, measured in `gno test` as
  (N evals − the same setup with no eval) / N. No transaction overhead.
- **full tx**: a whole MsgCall on a live chain (signature, model load, eval, storage).
- **cold call**: the earliest transaction that touches a stored model also pays
  the object-load cost of reading it.

Toolchain: gno built from tag `chain/onyx` (5cdbc25), the code line onyx-1 runs.

## Engine (`p/citadel/gm`), eval-only, `gno test`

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

## Live chain

Filled in from `tools/scenario.py` runs (P7): full tx and cold-call figures
for onyx-1, then gnoland-1.
