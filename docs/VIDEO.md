# Demo video: script and shot list (2 min 30 s)

Silent screen capture with captions works; a voice-over can read the captions as written.
Record on mainnet if it is live, otherwise on Onyx testnet (release v2c). Keep the browser at 1280x800.

| Time | Shot | Caption |
|---|---|---|
| 0:00-0:12 | README top on GitHub | "XORealm: AI guards for anything on gno.land that moves money. The model can only make the rules stricter." |
| 0:12-0:30 | `docs/GUARD.md` section list: breaker, hold queue, tighten-only hook, shadow, timelocked switch, presets | "A library any lending pool, perps market, swap or game can import." |
| 0:30-0:55 | gnoweb lending page: breaker PAUSED after the 30% simulated crash; the refused receipt | "A price crash trips the breaker. The next borrow is refused, and the receipt says why." |
| 0:55-1:10 | lending page after `Resume`: the next borrow is paid | "The council resumes; borrowing works again. Repay was never blocked." |
| 1:10-1:25 | lending page: "Pending switch: hub model N at height H" | "A new model goes live only after a notice period, announced on-chain." |
| 1:25-1:45 | Hub home, then `:bench/1`: the leaderboard (tic-tac-toe 8/8) | "Protocols pick models on shared benchmarks, scored on-chain by anyone." |
| 1:45-1:55 | terminal: `hub.SelfTest(3, 0, 3)` returns `3 3` | "Check any model's claims yourself, free." |
| 1:55-2:10 | web page: draw a digit, press *Read it on-chain*; scores appear | "Models are real neural nets: a 784-1024-1024-10 net reads digits at 98.34%, inside the realm." |
| 2:10-2:20 | tic-tac-toe game page | "A game model that never loses, checked against every possible game." |
| 2:20-2:30 | docs/CLAIMS.md table | "451 mutants caught, 46 live steps with transaction hashes. Every claim maps to a check you can run." |

Before recording the 1:10 shot, the council proposes the wallet net (hub model 1: 8 input bytes, 3 scores) with `lending.ProposeModel(1)`.
Commands for the terminal shots are printed by `tools/scenario.py` and on each model, game and receipt page.
