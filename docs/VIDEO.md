# Demo video: script and shot list (2 min 30 s)

Silent screen capture with captions works; a voice-over can read the captions as written.
Record on mainnet if it is live, otherwise on Onyx testnet. Keep the browser at 1280x800.

| Time | Shot | Caption |
|---|---|---|
| 0:00-0:12 | README top on GitHub | "XORealm runs trained neural networks inside gno.land realms. Every prediction is computed by the chain and replayable for free." |
| 0:12-0:40 | web page: draw a 7, press *Read it on-chain*; scores appear | "Draw a digit. A 784-256-10 binary net reads it inside the realm: 13.9M gas of real computation, answered by a free query." |
| 0:40-0:55 | click *Copy command*, paste in a terminal, run it; same scores | "Anyone can replay the exact query and get the same answer." |
| 0:55-1:10 | gnoweb registry page: model list, then the digit model page (hash, shape, replay line) | "Models live in a registry, pinned by SHA-256. Any realm can call them." |
| 1:10-1:25 | terminal: `tools/scenario.py` output line "registry.Finish on tampered bytes ... hash mismatch" | "Change one bit of a model and the registry refuses it." |
| 1:25-1:50 | gnoweb vault dashboard: cap meters, confirmed recipient, decisions table | "The vault: an agent spends only inside the owner's limits: per payment, per day, lifetime, approved recipients." |
| 1:50-2:10 | the held REVIEW payment with Approve/Cancel links; then its receipt page: scores, features that fired, the counterfactual | "Inside those limits, the on-chain model pays ordinary payments, holds unusual ones for the owner, and explains why." |
| 2:10-2:22 | terminal: `vault.Replay(...)` and `registry.Eval(...)` returning the receipt's scores | "Every decision replays to the same scores." |
| 2:22-2:30 | docs/CLAIMS.md table | "Every claim maps to a check you can run. Built on gno.land." |

Commands for the terminal shots are printed by `tools/scenario.py` and on each receipt page.
