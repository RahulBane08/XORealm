# Guard API (`p/xorealm/guard`)

Ready-made "AI with limits" for any realm that pays out. Moved out of `r/xorealm/vault` (vault.gno + features.gno) with no behaviour change: the wallet model sha `a7019cd2…ea8f`, goldens, `vault_sim.py` (TestSim) and every vault test assertion stay identical.

A p/ package cannot import r/ and its globals are frozen after init, so: the model call is **injected** (a func the realm passes), and all mutable state lives in a `*State` the **realm owns** and stores. The guard never panics on a limit; it returns a reason, and the realm adds its own prefix (`"vault: " + reason`), so existing messages do not change.

```go
package guard

const (HistCap = 64; NFeatures = 64; MaxAmount = 1e15; MaxWeek = 1e16; MaxPaymentsPer24h = 32
       NearPre = 4; NearSuf = 4; NearBit = 56; AllowMargin = 2; MaxConfirmed = 32)
const (Allow = 0; Review = 1; Block = 2)
func VerdictName(v int) string // a func, not an exported slice (frozen backing array)

type Limits struct{ PerTx, PerDay, Lifetime, NewPerDay int64; RecipientsPerDay int; WeekRef int64 }

// Model scores 8 feature bytes -> [ALLOW, REVIEW, BLOCK]. The vault passes
// func(f string) []int { s, _ := hub.EvalBytes(id, f); return s }.
type Model func(feat string) []int

// State is one wallet's guard state, owned and stored by the realm. Fields are
// exported (the realm renders them; a realm embeds *State, so v.PerTx works).
type State struct{ Limits; LifetimePaid int64; Confirmed []string; Hist []HistTx; HistConf []bool; Week [168]Bucket; OwnerT int64 }

func NewState(l Limits, ownerT int64) *State
func (s *State) IsConfirmed(to string) bool
func (s *State) Confirm(to string) string            // "" or "too many confirmed recipients"; idempotent, as today
func (s *State) Unconfirm(to string)                 // no-op when absent, as today

// Check returns "" or the earliest broken hard limit, in today's order:
// "amount must be positive", "over the per-payment cap", "over the 24h cap",
// "over the lifetime cap", "insufficient balance", "too many payments in 24h",
// "too many recipients in 24h", "over the 24h cap for unconfirmed recipients".
// (frozen stays a realm check, before Check.)
func (s *State) Check(to string, amount, bal, t int64) string
func (s *State) Record(to string, amount, t int64)  // after a payout: history, ring, lifetime
func (s *State) Features(to string, amount, bal, t int64) string // 8 bytes, v2 layout
func (s *State) Window(t int64, to string) (count, sum, newSum int64, recipients int) // for Render meters
func (s *State) WeekTotals(t int64) (count, sum int64)

func Decide(scores []int, feat string) int          // risk wins ties; ALLOW needs lead >= AllowMargin; bit 56 vetoes ALLOW
func Judge(m Model, feat string) (scores []int, verdict int)
func (s *State) Counterfactual(m Model, to string, amount, bal, t int64) string // same text as today

// Replay re-runs m + Decide on recorded feature bytes; ok = scores and verdict both match.
// Receipts stay in the realm (their outcome text is realm-specific).
func Replay(m Model, feat string, scores []int, verdict int) (ok bool, gotScores []int, gotVerdict int)
```

Stays in the realm: escrow and banker sends, the re-entrancy latch, ownership, the agent and its lease, the held payment + ReviewTTL, strikes/StrikeLimit + freeze, the receipt ring and its realm-specific outcome text, Render.

Decided after Codex design round 1 (`build/codex-guard-design.txt`):
- The vault keeps a `checkLimits` wrapper: frozen checked before `"vault: " + Check(...)`, at the same points in Propose and Approve; the model is resolved after the checks; state (balance + Record) before the send; Touch stays in `ownerOf`; address canonicalisation stays in the realm.
- Port byte for byte: Record's `hour%168` reset, `Height = 0`, paired truncation of hist/histConf to 64; `weekTotals` (age 0..167) separate from `Window` (age <= 24, counts the candidate) and the encoder's strict `< 86400`; `featState`, `contains`, `nearMatch`, the `"vault: bad amount/balance"` panic; confirmed-list order; counterfactual on pre-payment state with both text templates.
- The `Model` closure is call-local (captures the resolved model ID), never stored in State.
- The realm keeps `Replay(id, n)` and its exact output; the public verifier re-hashes the hub's raw bytes against the receipt's sha before evaluating.
- Built 15 Dec: fields exported instead of accessors (simpler; tests seed `Week`/`Hist` directly).

## Guard v2 (15 Dec): building blocks for any protocol that moves money

One rule runs through all of it: **the model can only tighten.** The protocol's own rules give a verdict; a model may raise it (ALLOW -> REVIEW/BLOCK, REVIEW -> BLOCK), never lower it. Flows that must always go through (repay, deposit, closing a position, liquidation) are never refused by a breaker, because a breaker that blocks them would brick the protocol.

Typical call order in a realm: preset check (rule verdict) -> `Gate`/`GateShadow` (model) -> on REVIEW `HoldQueue.Add`, on ALLOW pay and commit the outflow -> store scores, verdicts and the shadow run in the receipt.

### Breaker (`breaker.gno`)
```go
func NewBreaker(window, step, maxOut, maxMoveBps int64) *Breaker // window/step <= 256 buckets; 0 = rule off
func (b *Breaker) Out(amount, t int64) string    // "" and recorded, or refused; over the window limit -> trips, not recorded
func (b *Breaker) Record(amount, t int64) string // already happened: always recorded; over the limit -> trips
func (b *Breaker) Price(p, t int64) string       // trips when (hi-lo)/lo in the window > maxMoveBps; 0 < p <= 2^42
func (b *Breaker) Trip(reason string, t int64)   // by hand (owner, council, model)
func (b *Breaker) Resume(t int64)                // outflow keeps counting; the price window restarts
```
A sliding window of `window/step` buckets: an amount stops counting between `window-step` and `window` seconds after it left. Time may not go back. Exactly at a limit is allowed; one over trips. The caller must not panic after a trip, or the trip is reverted with it. Who may Resume is the realm's decision.

### Hold queue (`hold.gno`)
```go
func NewHoldQueue(ttl int64, cap int) *HoldQueue // cap <= 64
func (q *HoldQueue) Add(to string, amount, ref, t int64) (id int64, expired []Hold) // panics "hold: queue full"; call Full before it
func (q *HoldQueue) Take(id, t int64) Hold   // approve; panics on an expired hold
func (q *HoldQueue) Cancel(id int64) Hold    // live or expired
func (q *HoldQueue) Sweep(t int64) []Hold    // removes and returns expired holds, oldest to newest (mark their receipts)
func (q *HoldQueue) LiveSum(t int64) int64   // count it against the balance, or approvals can overdraw
```
Generalises the vault's single pending slot. A hold is live while `t - Created < TTL`; IDs start at 1 and are never reused.

### Tighten-only hook (`tighten.gno`)
```go
func Tighten(rule, model int) int // the stricter verdict; panics outside ALLOW..BLOCK
func Gate(rule int, m Model, feat string, p Policy) (scores []int, modelV, final int)
```
A BLOCK rule does not run the model (`modelV = NotRun`, no eval gas). Scores that are not 3 long count as REVIEW. A policy (nil = `Decide`) that answers outside the verdicts panics, which refuses the transaction. A grid test over 2,058 rule/score cases checks `final >= rule` and `final >= modelV`.

### Shadow model (`shadow.gno`)
```go
func GateShadow(rule int, live, shadow Model, feat string, p Policy) (scores []int, modelV, final int, sh ShadowRun)
func (t *ShadowTally) Add(final int, sh ShadowRun) // N, Agree, Stricter, Looser, Failed
```
The shadow runs on every decision, BLOCK rules included, and never changes `final` (grid test, 768 cases). `sh.Would = Tighten(rule, shadow verdict)` is what the outcome would have been. A shadow that panics is recorded as `Failed` and the payment goes on. **Limit:** a shadow that runs out of gas cannot be recovered from, so a realm shadows only models whose eval gas it has measured.

### Timelocked model switch (`switch.gno`)
```go
func NewSwitch(live ModelRef, delayBlocks int64) *Switch
func (s *Switch) Propose(m ModelRef, h int64) // live from h+Delay
func (s *Switch) Cancel(h int64)              // only before activation
func (s *Switch) Apply(h int64) bool          // call before each decision; true when a switch just took effect
func (s *Switch) Current(h int64) ModelRef    // the model live at h, applied or not
```
`ModelRef` is the hub ID plus the sha256, so a reused ID cannot slip in another model. Removing the model is a switch too (removal loosens, since a model only tightens). Delay is fixed at creation (at most 10,000,000 blocks).

The switch emits no events: the owning realm emits `ModelSwitchProposed`, `ModelSwitchCancelled` and `ModelSwitched` (when `Apply` returns true), so each event carries that realm's own `pkg_path` and no other realm can emit one in its name (apps/lending does this; filetest `switch_events_filetest.gno`). An earlier version took the realm's `cur` and emitted from the guard package, so every event carried the shared guard `pkg_path` plus a `realm` attribute; events emitted by the owning realm are simpler and cannot be emitted in its name.

**Onyx lesson (15 Dec, measured with probe packages and the chain's enable verdicts):** the chain type-checks a package when it is enabled, more strictly than local `gno test`/`gno lint` v1.8.1. It refused guard v2 for parameters named after builtins (`cap`, `max`) and for `cur` used as an ordinary variable name. `tools/deploy.py` now refuses both before it spends anything.

### Presets (`presets.gno`)
| Preset | Rule verdicts | Breaker |
|---|---|---|
| `Lending` | per-borrow cap; liquidity; utilisation after the borrow > review -> REVIEW, > max -> BLOCK | borrow outflow per window (`Borrow` judges, `CommitBorrow` records); `Observe(borrowed, supplied)` trips on utilisation over max |
| `Perps` | position after the open > review -> REVIEW, > cap -> BLOCK | liquidated notional per window (`Liquidation` never refuses, trips "liquidation burst"); mark-price move (`Mark`) |
| `Swaps` | trade size vs the input reserve > review -> REVIEW, > max -> BLOCK; empty pool | `Executed(out, price)` records the output per window and the post-trade price (price impact over the window) |

Basis-point checks compare exact 128-bit products (`math/bits.Mul64`), so large reserves do not overflow. Lending's `Borrow` must come after the collateral check: a borrow that would take the window over its limit trips the breaker.

### Ranges (after Codex review round 1, 15 Dec)
- Amounts: `0 < amount <= MaxAmount` (1e15) in `Out`, `Record` and `HoldQueue.Add`; a breaker bucket saturates at 2^53, so window sums never wrap. `maxOut <= 2^53`.
- Time: every breaker entry point checks that time does not go back (`Out` even when paused, `Trip`, `Resume` before it changes anything). `Record` never refuses: an earlier time counts at the latest one. `HoldQueue.Add` needs `t >= 0` and no earlier than the newest hold, which keeps holds oldest to newest. TTL is at most 100 years.
- A shadow that panics, even with `panic(nil)`, is recorded as failed.
- Switch heights: `0 <= h <= 2^62 - Delay`.
- `Lending.Borrow` checks liquidity as `amount > supplied - borrowed`, so it cannot wrap.

### Verification (15 Dec)
Guard suite green: boundary tests for every limit (exactly at it allowed, one over refused). `tools/mutate.py guard`: 188/188 mutants RED. Eval gas of v2 calls not measured yet.
