# Vault threat model

## What the vault promises

The **limits** decide how much any agent can ever move. They hold whatever the
model says, and they are checked again when the owner approves a held payment:

| Limit | Rule |
|---|---|
| Per payment | `amount <= perTx` |
| Rolling day | paid in the last 24 to 25 hours (hour buckets) `+ amount <= perDay` |
| Lifetime | `lifetimePaid + amount <= lifetime`, across every agent the vault ever had |
| Unconfirmed recipients | paid to unconfirmed addresses in the rolling day `+ amount <= newPerDay` (0 = confirmed only) |
| Recipients per day | distinct recipients in the rolling day, including this one, `<= recipientsPerDay` |
| Payments per day | at most 32 |
| Agent lease | proposals stop at the lease end; the owner can revoke or replace the agent at any time |
| Balance | never pays more than the vault holds |

So the most a lost agent key can cost is `min(lifetime - lifetimePaid, balance)`,
paced by `perDay`. Evidence: `TestCapBoundaries`, `TestLifetimeCapSurvivesAgentRotation`,
and 2,565 simulated proposals with the invariants checked after every step
(`tools/vault_sim.py`, 0 violations). Every limit has a mutant that turns the suite red
(`tools/mutants/vault.py`, 31/31).

The **model** sorts payments that are inside the limits. ALLOW pays; REVIEW holds the
payment for the owner (one at a time, 24 hours); BLOCK refuses it and adds a strike, and
two strikes freeze the vault until the owner unfreezes it. Every decision leaves a receipt
with its features, scores, a measured counterfactual and a free replay query.

## Who we defend against

**In scope: the agent key is lost or the agent misbehaves, and the owner is offline.**
The limits bound the loss. The model adds an early signal: payments that look unlike the
vault's own history (new recipients, large shares of the balance, bursts, odd hours,
lookalike addresses) go to REVIEW or BLOCK, so the owner sees them on the dashboard.

**Stated limits of the model (from our own measurements):**
- A patient attacker who stays inside the limits and mimics normal payments can drain the
  limits over time. In the research harness, a blind script paying 1.9% every 2 hours to
  one reused address took the full lifetime limit from 26 of 100 vaults against the best
  research model (mean 0.186 of the vault, median 0, max 0.5 of the vault = the full
  lifetime limit). This is why the limits are the guarantee and the model is triage.
- Those attack figures come from the research models
  (`research-1215/reviews/claude-adversary.md`), not from the shipped v2 net. The shipped
  net is trained on synthetic data (`tools/wallet/`) and has not been adversarially trained.
- **Measured on the shipped net (15 Dec, `tools/attack_vault.py`, seed 1215, 200 vaults).**
  Each vault has 30 days of normal use; then a hijacked agent sends to its own new address
  for 14 days while the owner is away. In 58 vaults the owner's limit for unconfirmed
  recipients is 0, so the limits alone stop every such payment. In the other 142, as a share
  of what the limits alone let through:

  | Attacker | Takes anything | Mean take | Median |
  |---|---|---|---|
  | Blind (largest in-limit amount, no model access) | 51 of 142 vaults | 19.3% | 0% |
  | White-box (tries amounts with the free `Preview`, sends only what gets ALLOW) | 142 of 142 | 98.8% | 100% |

  The model holds most of what a blind attacker tries (mostly as REVIEW, never BLOCK in this
  run). Against an attacker who checks each payment with `Preview` beforehand, it adds almost
  nothing: that attacker gets about what the limits allow. (Shares above 100%, up to
  106%, happen because the limits-only attacker is greedy, not optimal.) With the owner
  active every day (`--owner-active`) the blind take rises to a 44.4% mean and the white-box
  take falls to 88.1%. Seed 7 gives the same picture (blind 17.9%, white-box 98.1%).
  **So: the limits are the security boundary. An owner who wants new recipients stopped
  outright sets the unconfirmed-recipient limit to 0.**
- The model and its weights are public (that is what makes decisions replayable). An
  attacker can run the model offline and choose payments it ALLOWs. The limits still bound
  the result.
- The lookalike bit covers addresses that share the leading 6 and trailing 4 characters with a
  confirmed recipient. Other lookalike patterns are left to the confirmed-recipient limit.

**Out of scope:** a stolen owner key (the owner can withdraw everything by design), bugs
in the gno.land VM or banker, and front-end phishing of the owner.

## Owner recovery

`Withdraw` works at any time, frozen or not. `Freeze`, `RevokeAgent`, `SetAgent` and
`RemoveRecipient` take effect immediately; revoking or replacing the agent also cancels a payment
it left held for review. Only the owner can deposit, so no one else can shift the balance the
features read. Owner actions also update the "owner inactive"
features, so an absent owner makes the model more careful.

## The Model Hub (15 Dec)

- **Pinning.** Apps pin a model by SHA-256 (`ByHash`), never by ID; the Hub refuses a second
  upload of the same hash, and `Finish` re-hashes the received bytes.
- **Who controls a listing.** The uploader of a hash owns its listing, test cases and fee. Anyone
  can upload a public model's bytes before its author does. The apps therefore never depend on a
  fee being zero: with a fee set they use the free read (`EvalHexScores`), which counts no use.
- **Fees.** A user call must send exactly the fee in ugnot; a realm pays from credit deposited for
  it (a plain transfer to the Hub earns no credit). Overpaying, underpaying, other denominations and
  missing credit are each rejected with a named message, and the whole transaction reverts.
- **Bounded work.** Listings are size-capped and checked before work; `SelfTest` runs a bounded
  batch; `ByTag` pages are at most 50 with offset at most 1,000; Render never evaluates a model.

## Guard v2 and the lending demo (15 Dec)

- **The rules decide; the model only tightens.** `guard.Gate` returns the stricter of the rule
  verdict and the model's; a model that returns the wrong number of scores counts as REVIEW. A
  compromised or wrong model can hold or refuse more, never pay out more than the rules allow.
- **A new model needs notice.** `guard.Switch` makes a proposed model live only `Delay` blocks
  later (lending: 100 blocks) and the realm emits the proposal, so users can see it coming.
  Removing the model is timelocked too, since removal loosens.
- **The breaker bounds damage per window.** Borrow outflow per hour, a price move within the hour
  (measured against the last known price, so a jump after a quiet hour still counts) and
  utilisation after withdrawals each pause new borrows until the council resumes. Repay and
  withdrawals are never blocked.
- **Who can grief it.** Anyone with enough collateral can trip the outflow breaker by asking for
  more than the window has left; that is the point of a breaker, and the council resumes it. A
  benchmark's abandoned scoring runs give up their slot after 1,000 idle blocks.
- **Demo limits.** The lending collateral has no value and its price is set by the council (a
  simulated oracle); there is no liquidation. The library's presets for perps and swaps are tested
  but not deployed as apps.

## Mainnet money review (16 Dec)

Before mainnet, every path by which ugnot enters or leaves a realm was reviewed (Claude and four
Codex rounds), and these changes were made, each with tests that a mutation turns red:

- **Lending: the council supplies.** The collateral is a free demo token, so supply comes from the
  council alone. The demo script withdraws the council's supply at the end, so the pool rests at 0.
- **Each call states whether it takes ugnot** (every realm). Payable calls credit what they receive;
  every other call accepts a direct call only without coins attached, so every ugnot a realm holds
  is on a balance. Calls from other realms work as before.
- **Vault `Approve` and `Cancel` name the receipt** the owner reviewed; if another payment is held
  by then, nothing is paid.
- **Deposit limits cannot overflow** (vault balance, hub credit): the check is `amount > limit - balance`.
- **An expired lending hold reads as expired** on its receipt and page before any sweep;
  approving it returns "expired", and cancelling it keeps the expiry. (Once a later borrow has swept
  it from the queue, its receipt shows the expiry and `Approve` reports "hold: not found".)
- **Model ownership at publish time.** Model files are public, so anyone may register the same
  bytes before us; `tools/upload.py` reuses a registered model only if the publishing key uploaded it.

Payments credited from `unsafe.OriginSend` are taken only on a direct user `MsgCall`
(`IsUserCall()`: the caller's package path is empty); a `MsgRun` caller is `/e/<addr>/run`, so it
takes the realm path (checked in the gno v1.8.1 source).

Scope: balances come from each realm's payable calls (a plain bank transfer to a realm is outside
that bookkeeping); hub credit deposited for a realm belongs to that realm and is withdrawn by it; a
benchmark leaderboard holds up to 100 finished runs.
