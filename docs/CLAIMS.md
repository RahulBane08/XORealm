# Claims and evidence

Every claim in the README and the submission maps to a row here: the evidence, and how to
check it yourself.

| Claim | Evidence | Re-check |
|---|---|---|
| Trained neural nets run inside gno.land realms, metered in gas | `gno/p/xorealm/gm`, used by the Hub (and the 14 Dec registry) and through it by the vault, tic-tac-toe and digits apps | `gno test ./gno/...` |
| The engine's results equal an independent Python reference | 1,300 wallet + 256 digit goldens exact; 1,000 random nets / 4,041 inputs, 0 mismatches | `python3 -I tools/gen_diff.py gno/p/xorealm/gm/z_diff_gen_test.gno 1215 1000` then `gno test` in `gno/p/xorealm/gm` |
| Malformed models are rejected before allocation | `validate` in `gm.gno`, one test per rule (`TestParseRejects`) | `gno test -run TestParseRejects` |
| The tests catch real bugs | mutation runs: engine 20/20, hub 53/53, guard 34/34, vault 23/23, tic-tac-toe 18/18, digits 12/12, plus the 14 Dec registry 14/14 and digits 10/10: 184 mutants, every one turns its suite red | `python3 -I tools/mutate.py <gm\|hub\|guard\|vault\|tictactoe\|digits2\|registry\|digits> <scratch dir>` |
| Digit net eval: 13.9M gas; wallet net eval: 0.31M gas (eval-only) | `tools/gas_gm.py`, budgets enforced in CI | `python3 -I tools/gas_gm.py` |
| The digit net reads MNIST digits at 97.45% (784-512-10, apps/digits); the 14 Dec 784-256-10 net: 96.2% | `models/digits/eval-2026-12-15.log`: the Python GM1 reference on the 10,000 MNIST test images (exact integer evaluation); 93.67% on augmented digits | `uv run --with numpy --with torch python3 -I tools/digits/train.py eval`; goldens 256/256 in `apps/digits` tests |
| The largest metered single-transaction classifier we found | 784-256-10 binary net, 13.9M gas per eval; a scan of 601 hackathon builds and gno.land `examples/` found no on-chain trained inference | `research` notes (scan of 14 Dec 2026) |
| Models are pinned by SHA-256; changed bytes are rejected | Hub `Finish` re-hashes; a one-bit change is rejected live on Onyx | `tools/scenario.py` step "hub.Finish on tampered bytes" (`docs/evidence-onyx-hub.json`); `TestFinishRejects` |
| Every decision can be replayed for free | `digits.Classify`, `vault.Replay`, `tictactoe.Replay`, `hub.Eval`, `hub.SelfTest` are non-crossing (qeval) | the replay lines on each receipt page |
| The Hub keeps everything the registry did and adds listings, test cases, usage and per-call fees | `gno/r/xorealm/hub` tests (copied registry tests + `market_test.gno`); live: 3 models, SelfTest 6/6, 6/6, 3/3 | `gno test ./gno/r/xorealm/hub`; `docs/evidence-onyx-hub.json` |
| A fee cannot be skipped or paid twice | a user sends exactly the fee; a realm pays from deposited credit; wrong fee, non-ugnot send, missing credit each rejected with a named message | `TestUsePaidByUser`, `TestUsePaidByRealm` |
| The tic-tac-toe AI never loses | the model as O against every possible X move sequence: 0 losing lines; 99.28% agreement with minimax on all 2,097 O-to-move positions | `uv run --with numpy python3 -I tools/tictactoe/train.py 1024 3` (prints both); Gno == Python on all 2,097 positions (`TestGoldensAllPositions`) |
| The guard moved out of the vault with no behaviour change | vault assertions unchanged; vault_sim parity exact on 2,565 proposals; wallet model sha unchanged | `git show 7cbfd15`; the vault_sim row below |
| The web encoder matches the Python encoder bit for bit | 26 shared vectors | `node web/test-encode.mjs` |
| The vault's caps bound what any agent can move | each cap tested at its exact boundary; 2,565 simulated proposals with invariants checked after every step | `tools/vault_sim.py`, `vault_test.gno` |
| The on-chain vault decisions equal the Python spec | verdict, 64 feature bits, scores and counterfactual exact on 2,565 proposals made through the realm | `python3 -I tools/vault_sim.py gno/r/xorealm/apps/vault/z_sim_gen_test.gno 1215 60 45` then `gno test` |
| Measured on the shipped wallet net: the model holds most of a blind hijacked agent's payments to a new address, but an attacker who checks each payment with the free `Preview` gets about what the limits allow | 200 simulated vaults: blind attacker takes 19.3% of the limits-only take (mean), white-box 98.8%; harness checked with a stub always-ALLOW model (blind then takes 100%) | `python3 -I tools/attack_vault.py 1215 200` |
| The model alerts on naive or scripted attacks that caps alone do not show (synthetic) | research harness: the base model alerted on 53% of scripted attacks, sweeps and splits 96-100% | `research-1215/reviews/claude-adversary.md` (research model, not yet re-measured on the shipped net) |

## Scope, stated plainly

- The wallet model is trained on synthetic data; its accuracy (91.3% test, 87.2% shifted) measures
  how well it learns the generator, not real-world fraud.
- The caps are the guarantee. The model sorts in-limit payments and explains each decision. A
  patient attacker who mimics normal payments stays within the caps; see `docs/THREAT-MODEL.md`.
- On a vault with no history the model's verdicts do not grow steadily with the amount; the demo
  script picks its amounts with the free `Preview` query and prints them.
