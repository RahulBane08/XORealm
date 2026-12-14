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
ByTag(tag string, offset, limit int) []int   // tag index (stale entries removed on edit), newest first, limit <= 50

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
//   validates input first; fee > maxFee -> "hub: fee above maxFee".
//   user call: OriginSend must be exactly fee ugnot (also 0 for free) -> else "hub: wrong fee".
//   realm call: credit[previous realm] -= fee -> short = "hub: fee not paid".
//   pays exactly fee to the creator, uses[id]++, emits ModelUsed(id, caller, fee).
Uses(id int) int
```

Render: `""` = browse (newest 50, tag filter links, counts) · `?tag=game` · `model/<id>` = listing, sha, size, shape, gas estimate (one eval, measured per shape), SelfTest passed/total, uses, fee, `supersedes` link, and a copy-paste snippet:

```go
import "gno.land/r/<deployer>/xorealm/hub"
id := hub.ByHash("<sha>")              // pin by hash, not by ID
if id == 0 { panic("model not on hub") }        // check before calling
scores, class := hub.Use(cross, id, inputHex, maxFee) // or hub.EvalHexScores(id, inputHex): free
```

Decided after Codex round 1: OriginSend for direct calls + deposited credit for realm calls (a bare transfer earns nothing); listing stays editable, sha and supersedes never change.
