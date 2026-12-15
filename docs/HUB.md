# Model Hub API (`r/xorealm/hub`)

A copy of `r/xorealm/registry` (all its functions, caps and tests kept) plus listing metadata, on-chain test cases, usage counts and an optional per-call fee. The old registry stays live and untouched.

```go
// --- kept from registry (same signatures) ---
Begin(cur, name, totalBytes, sha256hex) int; Append(cur, id, chunk) int; Finish(cur, id) int; Cancel(cur, id)
UploadStatus, Count, Exists, Info, Sha256, InBytes, ByHash, Raw, Verify, EvalBytes, EvalHexScores, Eval  // free, non-crossing

// --- listing (creator only, any time after Finish; model bytes never change) ---
const MaxTitle=64; MaxTag=24 /*[a-z0-9-]*/; MaxDesc=512; MaxInFmt=160; MaxLabels=16; MaxLabelLen=24; MaxLicense=32
SetListing(cur realm, id int, title, tag, desc, inputFormat, labelsCSV, license string, supersedes int)
//   supersedes: set once (frozen); a finished same-creator model with a lower id and no successor yet (linear chain)
//   labels: count must equal the model's outputs
Listing(id int) (title, tag, desc, inputFormat, labelsCSV, license string, supersedes int)
ByTag(tag string, offset, limit int) []int   // tag index (stale entries removed on edit), newest to oldest, limit <= 50, offset <= 1000

// --- on-chain test cases (creator only) ---
const MaxTests = 32
AddTest(cur realm, id int, inputHex string, expected int)  // input length == InBytes, 0 <= expected < outputs
Test(id, i int) (inputHex string, expected int); Tests(id int) int
SelfTest(id, from, n int) (passed, ran int)                  // bounded batch (gas), free; Render never evaluates

// --- usage + fee (Codex design round 1: payment is bound to one call) ---
SetFee(cur, id, feeUgnot int64); Fee(id) int64          // creator only, 0..1e12
Deposit(cur, forAddr address)   // user call with -send ugnot: credit[forAddr] += sent (a realm's prepaid balance)
Withdraw(cur, amount int64)     // caller takes back unused credit
Credit(addr address) int64
Use(cur, id, inputHex string, maxFee int64) (scores []int, class int)
//   checks the input before anything else; fee > maxFee -> "hub: fee above maxFee".
//   user call: OriginSend must be exactly fee ugnot (also 0 for free) -> else "hub: wrong fee"
//   (a non-ugnot send: "hub: send ugnot only"). Input length is checked before any work.
//   realm call: credit[previous realm] -= fee -> short = "hub: fee not paid".
//   pays exactly fee to the creator, uses[id]++, emits ModelUsed(id, caller, fee).
Uses(id int) int
```

Render: `""` = browse (newest 50, tag links, uses, fee) · `tag/<tag>` = one tag · `model/<id>` = listing, sha, size, shape, test-case count with the `SelfTest` call to run (Render never evaluates), uses, fee, `supersedes`/successor links, and a copy-paste snippet:

```go
import "gno.land/r/<deployer>/xorealm/hub"
id := hub.ByHash("<sha>")              // pin by hash, not by ID
if id == 0 { panic("model not on hub") }        // check before calling
scores, class := hub.Use(cross(cur), id, inputHex, maxFee) // or hub.EvalHexScores(id, inputHex): free
```

Decided after Codex round 1: OriginSend for direct calls + deposited credit for realm calls (a bare transfer earns nothing); listing stays editable, sha and supersedes never change.

Codex review T8 fixes: bounded SelfTest (negative start, huge n), ByTag offset cap, settled credit removed, size checks before work. Apps on the hub fall back to the free read when a model has a fee (its original uploader sets it), so a fee can never stall them.

## Benchmarks (15 Dec)

Anyone posts a shared test set for a tag; anyone scores any model of that tag against it on-chain; the hub renders a leaderboard. This is the "prove" step of the model lifecycle: a protocol picking a model for its guard compares candidates on the same cases, on-chain, instead of trusting each creator's own tests.

```go
PostBenchmark(cur, tag, title string, inBytes, classes int) int  // anyone; at most 16 per address
AddBenchCase(cur, bid int, inputHex string, expected int)        // creator only, before Seal; at most 64 cases
Seal(cur, bid int)                                               // creator only; needs >= 1 case; never undone
Score(cur, bid, mid, n int) (passed, ran, total int, done bool)  // anyone; runs the next n cases (1..64)
Benchmark(bid) (tag, title, creator string, inBytes, classes, cases int, sealed bool)
BenchCase(bid, i) (inputHex string, expected int)
BenchScore(bid, mid) (passed, ran, total int, done bool)
Leaderboard(bid, limit int) []int                                // finished runs, best to worst, limit 1..100
```
Render: `:benchmarks` (latest 50) and `:bench/<id>` (leaderboard: rank, model, passed/total, accuracy, finish height).

Rules:
- **Sealed means frozen.** Only a sealed benchmark scores, and nothing changes it afterwards (not even its creator), so a score cannot be moved after the fact.
- **Matching.** The model's listing tag must equal the benchmark's tag, and its input size and class count must match (`hub: tag mismatch`, `hub: shape mismatch`).
- **Batches.** `Score` keeps progress per (benchmark, model), so a big model is scored over several transactions with bounded gas each. A finished run cannot be re-run (`hub: already scored`); the result is deterministic anyway.
- **Ranking.** More cases passed, then the earlier finish height, then the lower model ID. Unfinished runs are not ranked. At most 100 runs per benchmark, open or finished (`hub: leaderboard full`); when it is full, the open run idle longest is evicted if its latest batch is more than `RunTTL` (1,000) blocks old, so abandoned runs cannot block the board. Finished runs are never evicted.
- **Distinct cases.** A case whose input is already in the benchmark is refused (`hub: duplicate case`), so one input cannot be weighted many times.
- **Batch size is the caller's.** `n` is at most 64, but 64 evals of a very large model can exceed a transaction's gas: pick `n` so `n` evals fit.
- **Tags can change.** Each batch checks the model's current tag. A finished score stays on the board if the creator later changes the listing tag: it was valid for these cases when it was made.
- **Public cases.** Anyone can read the cases, so a model can be trained on them: a score is evidence on known data, not a held-out result. A held-out benchmark (commit to the cases, reveal after scoring) is not built.

Verification (15 Dec): 6 tests on purpose-built 3-class models whose class is fixed by their thresholds, so each model's pass count is known in advance (leaderboard order, ties by height and ID, unfinished runs, cross-benchmark isolation). `tools/mutate.py hub`: 111/111 mutants RED (58 for benchmarks). Codex review round 1 (15 Dec): 5 findings, 4 fixed or documented above. Score gas per case is one model eval (see GAS.md); not re-measured for benchmarks.
