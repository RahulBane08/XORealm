# Claims and evidence

Every claim in the README and the submission maps to a row here: the evidence, and how to
check it yourself.

| Claim | Evidence | Re-check |
|---|---|---|
| Trained neural nets run inside gno.land realms, metered in gas | `gno/p/citadel/gm`, used by the registry, digits and vault realms | `gno test ./gno/...` |
| The engine's results equal an independent Python reference | 1,300 wallet + 256 digit goldens exact; 1,000 random nets / 4,041 inputs, 0 mismatches | `python3 -I tools/gen_diff.py gno/p/citadel/gm/z_diff_gen_test.gno 1215 1000` then `gno test` in `gno/p/citadel/gm` |
| Malformed models are rejected before allocation | `validate` in `gm.gno`, one test per rule (`TestParseRejects`) | `gno test -run TestParseRejects` |
| The tests catch real bugs | mutation runs: engine 20/20, registry 14/14, digits 10/10, vault 25/25 mutants turn the suites red | `python3 -I tools/mutate.py <gm\|registry\|digits\|vault> <scratch dir>` |
| Digit net eval: 13.9M gas; wallet net eval: 0.31M gas (eval-only) | `tools/gas_gm.py`, budgets enforced in CI | `python3 -I tools/gas_gm.py` |
| The digit net reads MNIST digits at 96.2% | `models/digits/summary.json` (10,000 test images, exact integer evaluation) | `spike` training log; goldens in `models/digits/golden.json` |
| The largest metered single-transaction classifier we found | 784-256-10 binary net, 13.9M gas per eval; a scan of 601 hackathon builds and gno.land `examples/` found no on-chain trained inference | `research` notes (scan of 14 Dec 2026) |
| Models are pinned by SHA-256; changed bytes are rejected | registry `Finish` re-hashes; a one-bit change is rejected live | `tools/scenario.py` step "registry.Finish on tampered bytes"; `TestFinishRejects` |
| Every decision can be replayed for free | `digits.Classify`, `vault.Replay`, `registry.Eval` are non-crossing (qeval) | the replay lines on each receipt page |
| The web encoder matches the Python encoder bit for bit | 26 shared vectors | `node web/test-encode.mjs` |
| The vault's caps bound what any agent can move | each cap tested at its exact boundary; 2,565 simulated proposals with invariants checked after every step | `tools/vault_sim.py`, `vault_test.gno` |
| The on-chain vault decisions equal the Python spec | verdict, 64 feature bits, scores and counterfactual exact on 2,565 proposals made through the realm | `python3 -I tools/vault_sim.py gno/r/citadel/vault/z_sim_gen_test.gno 1215 60 45` then `gno test` |
| The model alerts on naive or scripted attacks that caps alone do not show (synthetic) | research harness: the base model alerted on 53% of scripted attacks, sweeps and splits 96-100% | `research-1215/reviews/claude-adversary.md` (research model, not yet re-measured on the shipped net) |

## Scope, stated plainly

- The wallet model is trained on synthetic data; its accuracy (91.3% test, 87.2% shifted) measures
  how well it learns the generator, not real-world fraud.
- The caps are the guarantee. The model sorts in-limit payments and explains each decision. A
  patient attacker who mimics normal payments stays within the caps; see `docs/THREAT-MODEL.md`.
- On a vault with no history the model's verdicts do not grow steadily with the amount; the demo
  script picks its amounts with the free `Preview` query and prints them.
