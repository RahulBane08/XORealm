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

// State is one wallet's guard state: limits, the 64-entry history (+ the
// confirmed-when-paid flags), the 168-slot hour ring, confirmed recipients,
// the lifetime total and the last owner action time. Fields unexported.
type State struct{ /* limits, lifetimePaid, confirmed, hist, histConf, week, ownerT */ }

func NewState(l Limits, ownerT int64) *State
func (s *State) Limits() Limits
func (s *State) LifetimePaid() int64
func (s *State) Touch(t int64)                       // authenticated owner action (ownerT)
func (s *State) IsConfirmed(to string) bool
func (s *State) Confirmed() []string                 // copy
func (s *State) Confirm(to string) string            // "" or "too many confirmed recipients"; idempotent, as today
func (s *State) Unconfirm(to string)                 // no-op when absent, as today

// Check returns "" or the first broken hard limit, in today's order:
// "amount must be positive", "over the per-payment cap", "over the 24h cap",
// "over the lifetime cap", "insufficient balance", "too many payments in 24h",
// "too many recipients in 24h", "over the 24h cap for unconfirmed recipients".
// (frozen stays a realm check, before Check.)
func (s *State) Check(to string, amount, bal, t int64) string
func (s *State) Record(to string, amount, t int64)  // after a payout: history, ring, lifetime
func (s *State) Features(to string, amount, bal, t int64) string // 8 bytes, v2 layout
func (s *State) Window(t int64, to string) (count, sum, newSum int64, recipients int) // for Render meters

func Decide(scores []int, feat string) int          // risk first on ties; ALLOW needs lead >= AllowMargin; bit 56 vetoes ALLOW
func Judge(m Model, feat string) (scores []int, verdict int)
func (s *State) Counterfactual(m Model, to string, amount, bal, t int64) string // same text as today

// Receipt: what one decision needs to be replayed by anyone.
type Receipt struct{ Time, Height int64; To string; Amount int64; Feat string; Scores []int; Verdict int; ModelSha string; FeatVersion int }
func Replay(m Model, r *Receipt) (ok bool, scores []int, verdict int) // re-run m + Decide on r.Feat; ok = both match
```

Stays in the realm: escrow and banker sends, the re-entrancy latch, ownership, the agent and its lease, the held payment + ReviewTTL, strikes/StrikeLimit + freeze, the receipt ring and its realm-specific outcome text, Render.

Decided after Codex design round 1 (`build/codex-guard-design.txt`):
- The vault keeps a `checkLimits` wrapper: frozen first, then `"vault: " + Check(...)`, at the same points in Propose and Approve; the model is resolved after the checks; state (balance + Record) before the send; Touch stays in `ownerOf`; address canonicalisation stays in the realm.
- Port byte for byte: Record's `hour%168` reset, `Height = 0`, paired truncation of hist/histConf to 64; `weekTotals` (age 0..167) separate from `Window` (age <= 24, counts the candidate) and the encoder's strict `< 86400`; `featState`, `contains`, `nearMatch`, the `"vault: bad amount/balance"` panic; confirmed-list order; counterfactual on pre-payment state with both text templates.
- The `Model` closure is call-local (captures the resolved model ID), never stored in State.
- The realm keeps `Replay(id, n)` and its exact output; the public verifier re-hashes the hub's raw bytes against the receipt's sha before evaluating.
- Tests need seeded-bucket and history fixtures: add copied accessors (`History()`, `Week()`) for tests only.
