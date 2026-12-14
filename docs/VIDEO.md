# Demo video: script and shot list (2 min 30 s)

Silent screen capture with captions works; a voice-over can read the captions as written.
Record on mainnet if it is live, otherwise on Onyx testnet. Keep the browser at 1280x800.

| Time | Shot | Caption |
|---|---|---|
| 0:00-0:12 | README top on GitHub | "XORealm: publish an AI model once on gno.land, and any app can use it, verifiably." |
| 0:12-0:35 | gnoweb Hub home: the model table (title, tag, uses, fee); open the tic-tac-toe model page | "The Model Hub. Each model has a listing, a SHA-256 pin, test cases on-chain, a usage count and an optional fee." |
| 0:35-0:48 | terminal: `hub.SelfTest(2, 0, 32)` returns `6 6` | "Check a model's claims yourself: its test cases run on-chain, free." |
| 0:48-0:58 | the "Call it from your realm" snippet on the model page | "Using a model from your realm takes a few lines." |
| 0:58-1:20 | tic-tac-toe game page: the SVG board and move list; play a move; the AI answers in the same transaction | "Example 1: tic-tac-toe against a trained net. It never loses, checked against every possible game." |
| 1:20-1:30 | terminal: `tictactoe.Replay(1, 2)` returns `ok` | "Every AI move replays to the same scores." |
| 1:30-1:55 | gnoweb vault dashboard, then the held REVIEW receipt: scores, features that fired, the counterfactual | "Example 2: an agent wallet. Hard limits decide what is possible; the model holds unusual payments for the owner and explains why." |
| 1:55-2:10 | web page: draw a 3, press *Read it on-chain*; scores appear | "Example 3: draw a digit; a 784-512-10 net reads it inside the realm." |
| 2:10-2:20 | terminal: `scenario.py` line "hub.Finish on tampered bytes ... hash mismatch" | "Change one bit of a model and the Hub refuses it." |
| 2:20-2:30 | docs/CLAIMS.md table | "Every claim maps to a check you can run. Built on gno.land." |

Commands for the terminal shots are printed by `tools/scenario.py` and on each model, game and receipt page.
