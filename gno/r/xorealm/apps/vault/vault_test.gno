package vault

import (
	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
	"chain"
	"chain/banker"
	"encoding/hex"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"

	"gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
)

var (
	owner = testutils.TestAddress("owner")
	agent = testutils.TestAddress("agent")
	alice = testutils.TestAddress("alice") // confirmed recipient
	bob   = testutils.TestAddress("bob")   // unconfirmed recipient
	eve   = testutils.TestAddress("eve")
)

const gnot = int64(1000000)

func ugnot(n int64) chain.Coins { return chain.NewCoins(chain.NewCoin("ugnot", n)) }

func bal(a address) int64 { return banker.NewReadonlyBanker().GetCoin(a, "ugnot") }

func registerModel(cur realm, t *testing.T) {
	if hub.ByHash(WalletModelSha256) != 0 {
		return
	}
	b, err := hex.DecodeString(walletHex)
	urequire.NoError(t, err)
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("uploader")))
	up := hub.Begin(cross(cur), "wallet-v2", len(b), WalletModelSha256)
	hub.Append(cross(cur), up, b)
	hub.Finish(cross(cur), up)
}

// newVault registers the model, creates a vault (caps in GNOT), deposits
// dep GNOT and confirms alice. It returns the vault ID.
func newVault(cur realm, t *testing.T, perTx, perDay, lifetime, newPerDay, dep int64) int {
	registerModel(cur, t)
	testing.SetRealm(testing.NewUserRealm(owner))
	id := Create(cross(cur), agent, perTx*gnot, perDay*gnot, lifetime*gnot, newPerDay*gnot, 5, 30*86400, 0)
	testing.SetOriginSend(ugnot(dep * gnot))
	testing.IssueCoins(chain.PackageAddress(selfPath), ugnot(dep*gnot))
	Deposit(cross(cur), id)
	testing.SetOriginSend(nil)
	ConfirmRecipient(cross(cur), id, alice)
	return id
}

func hours(h int64) { testing.SkipHeights(h * 720) } // 5 s per block

// testing.SetRealm only lasts for the function that calls it, so every test
// sets the caller inline.

// payHistory makes n ALLOWed payments of amt ugnot to alice, one per day at
// the same hour, so the vault has an ordinary history.
func payHistory(cur realm, t *testing.T, id, n int, amt int64) {
	for i := 0; i < n; i++ {
		testing.SetRealm(testing.NewUserRealm(agent))
		v, _ := Propose(cross(cur), id, alice, amt)
		urequire.Equal(t, "ALLOW", v, "history payment "+itoa(i))
		hours(24)
	}
}

func itoa(i int) string { return registryJoin(i) }

func registryJoin(i int) string { return hub.JoinInts([]int{i}) }

func TestAllowPaysExactly(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 2, 50)
	before := bal(alice)
	payHistory(cur, t, id, 6, gnot)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n := Propose(cross(cur), id, alice, gnot)
	uassert.Equal(t, "ALLOW", v)
	uassert.Equal(t, before+7*gnot, bal(alice))
	b, paid, _, _, _ := Status(id)
	uassert.Equal(t, 43*gnot, b)
	uassert.Equal(t, 7*gnot, paid)
	verdict, outcome, amount, _, _, _, _ := ReceiptInfo(id, n)
	uassert.Equal(t, "ALLOW", verdict)
	uassert.Equal(t, "paid", outcome)
	uassert.Equal(t, gnot, amount)
	uassert.Equal(t, "verdict=ALLOW scores=", Replay(id, n)[:21])
}

func TestReviewHoldsThenApprove(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7) // an unusual hour
	testing.SetRealm(testing.NewUserRealm(agent))
	before := bal(bob)
	v, n := Propose(cross(cur), id, bob, 8*gnot) // large, new recipient, odd hour
	uassert.Equal(t, "REVIEW", v)
	uassert.Equal(t, before, bal(bob))
	b, _, _, _, held := Status(id)
	uassert.Equal(t, 44*gnot, b)
	uassert.True(t, held)
	_, _, _, _, _, _, cf := ReceiptInfo(id, n)
	uassert.True(t, len(cf) > 0, "counterfactual")
	// a second proposal waits for the held one
	uassert.AbortsWithMessage(t, cur, "vault: a payment is already held for review", func() { Propose(cross(cur), id, alice, gnot) })
	// only the owner approves
	uassert.AbortsWithMessage(t, cur, "vault: not the owner", func() { Approve(cross(cur), id, heldNo(id)) })
	testing.SetRealm(testing.NewUserRealm(owner))
	Approve(cross(cur), id, heldNo(id))
	uassert.Equal(t, before+8*gnot, bal(bob))
	_, outcome, _, _, _, _, _ := ReceiptInfo(id, n)
	uassert.Equal(t, "approved by the owner and paid", outcome)
}

func TestReviewCancelAndExpiry(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	testing.SetRealm(testing.NewUserRealm(owner))
	Cancel(cross(cur), id, heldNo(id))
	_, outcome, _, _, _, _, _ := ReceiptInfo(id, n)
	uassert.Equal(t, "cancelled by the owner", outcome)
	uassert.AbortsWithMessage(t, cur, "vault: nothing held for review", func() { Approve(cross(cur), id, heldNo(id)) })

	testing.SetRealm(testing.NewUserRealm(agent))
	v, n = Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	hours(25) // past ReviewTTL
	testing.SetRealm(testing.NewUserRealm(owner))
	uassert.AbortsWithMessage(t, cur, "vault: held payment expired", func() { Approve(cross(cur), id, heldNo(id)) })
	testing.SetRealm(testing.NewUserRealm(agent))
	Propose(cross(cur), id, alice, gnot) // clears the expired hold
	_, outcome, _, _, _, _, _ = ReceiptInfo(id, n)
	uassert.Equal(t, "expired without owner approval", outcome)
}

func TestApproveRechecksCaps(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 12, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, _ := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	// the owner pulls funds below the held amount; Approve must refuse
	testing.SetRealm(testing.NewUserRealm(owner))
	Withdraw(cross(cur), id, 40*gnot)
	uassert.AbortsWithMessage(t, cur, "vault: insufficient balance", func() { Approve(cross(cur), id, heldNo(id)) })
}

func TestHardLimits(cur realm, t *testing.T) {
	id := newVault(cur, t, 5, 8, 12, 1, 50)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: over the per-payment cap", func() { Propose(cross(cur), id, alice, 6*gnot) })
	uassert.AbortsWithMessage(t, cur, "vault: amount must be positive", func() { Propose(cross(cur), id, alice, 0) })
	uassert.AbortsWithMessage(t, cur, "vault: over the 24h cap for unconfirmed recipients", func() { Propose(cross(cur), id, bob, 2*gnot) })
	uassert.AbortsWithMessage(t, cur, "vault: bad address", func() { Propose(cross(cur), id, address(""), gnot) })
	testing.SetRealm(testing.NewUserRealm(eve))
	uassert.AbortsWithMessage(t, cur, "vault: not the agent", func() { Propose(cross(cur), id, alice, gnot) })
	testing.SetRealm(testing.NewUserRealm(owner))
	uassert.AbortsWithMessage(t, cur, "vault: not the agent", func() { Propose(cross(cur), id, alice, gnot) })
}

func TestLifetimeCapSurvivesAgentRotation(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 4, 9, 0, 50)
	for i := 0; i < 2; i++ {
		testing.SetRealm(testing.NewUserRealm(agent))
		Propose(cross(cur), id, alice, 4*gnot)
		hours(25)
	}
	_, paid, _, _, _ := Status(id)
	urequire.Equal(t, 8*gnot, paid, "both payments ALLOWed or approved")
	testing.SetRealm(testing.NewUserRealm(owner))
	SetAgent(cross(cur), id, eve, 86400)
	testing.SetRealm(testing.NewUserRealm(eve))
	uassert.AbortsWithMessage(t, cur, "vault: over the lifetime cap", func() { Propose(cross(cur), id, alice, 2*gnot) })
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: not the agent", func() { Propose(cross(cur), id, alice, gnot) })
}

func TestLeaseAndRevoke(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	testing.SetRealm(testing.NewUserRealm(owner))
	SetAgent(cross(cur), id, agent, MinLease)
	hours(2)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: lease expired", func() { Propose(cross(cur), id, alice, gnot) })
	testing.SetRealm(testing.NewUserRealm(owner))
	SetAgent(cross(cur), id, agent, 86400)
	RevokeAgent(cross(cur), id)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: not the agent", func() { Propose(cross(cur), id, alice, gnot) })
}

func TestFreezeAndWithdraw(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	testing.SetRealm(testing.NewUserRealm(owner))
	Freeze(cross(cur), id)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: frozen", func() { Propose(cross(cur), id, alice, gnot) })
	testing.SetRealm(testing.NewUserRealm(owner))
	before := bal(owner)
	Withdraw(cross(cur), id, 10*gnot) // always available
	uassert.Equal(t, before+10*gnot, bal(owner))
	uassert.AbortsWithMessage(t, cur, "vault: bad amount", func() { Withdraw(cross(cur), id, 41*gnot) })
	testing.SetRealm(testing.NewUserRealm(eve))
	uassert.AbortsWithMessage(t, cur, "vault: not the owner", func() { Withdraw(cross(cur), id, gnot) })
	testing.SetRealm(testing.NewUserRealm(owner))
	Unfreeze(cross(cur), id)
	_, _, _, frozen, _ := Status(id)
	uassert.False(t, frozen)
}

func TestDepositGuard(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	testing.SetRealm(testing.NewCodeRealm("gno.land/r/demo/relay"))
	testing.SetOriginSend(ugnot(gnot))
	uassert.AbortsWithMessage(t, cur, "vault: deposit must be a direct user call", func() { Deposit(cross(cur), id) })
	testing.SetRealm(testing.NewUserRealm(owner))
	testing.SetOriginSend(chain.NewCoins(chain.NewCoin("uother", 5)))
	uassert.AbortsWithMessage(t, cur, "vault: send ugnot only", func() { Deposit(cross(cur), id) })
	testing.SetOriginSend(nil)
	uassert.AbortsWithMessage(t, cur, "vault: send ugnot only", func() { Deposit(cross(cur), id) })
	testing.SetRealm(testing.NewCodeRealm("gno.land/r/demo/relay"))
	uassert.AbortsWithMessage(t, cur, "vault: create must be a direct user call", func() {
		Create(cross(cur), agent, gnot, gnot, gnot, 0, 1, 86400, 0)
	})
}

func TestBusyLatch(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	busy = true
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: busy", func() { Propose(cross(cur), id, alice, gnot) })
	testing.SetRealm(testing.NewUserRealm(owner))
	uassert.AbortsWithMessage(t, cur, "vault: busy", func() { Withdraw(cross(cur), id, gnot) })
	uassert.AbortsWithMessage(t, cur, "vault: busy", func() { Approve(cross(cur), id, heldNo(id)) })
	busy = false
}

func TestCreateValidation(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(owner))
	uassert.AbortsWithMessage(t, cur, "vault: bad agent", func() { Create(cross(cur), owner, 1, 1, 1, 0, 1, 86400, 0) })
	uassert.AbortsWithMessage(t, cur, "vault: caps must satisfy 0 < perTx <= perDay <= lifetime <= MaxAmount", func() { Create(cross(cur), agent, 2, 1, 5, 0, 1, 86400, 0) })
	uassert.AbortsWithMessage(t, cur, "vault: newPerDay must be between 0 and perDay", func() { Create(cross(cur), agent, 1, 2, 5, 3, 1, 86400, 0) })
	uassert.AbortsWithMessage(t, cur, "vault: recipientsPerDay must be between 1 and MaxPaymentsPer24h", func() { Create(cross(cur), agent, 1, 2, 5, 0, 0, 86400, 0) })
	uassert.AbortsWithMessage(t, cur, "vault: bad lease", func() { Create(cross(cur), agent, 1, 2, 5, 0, 1, 60, 0) })
}

// TestCapBoundaries: a payment exactly at a cap passes the limits; one ugnot
// more is refused.
func TestCapBoundaries(cur realm, t *testing.T) {
	id := newVault(cur, t, 5, 8, 50, 0, 50)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: over the per-payment cap", func() { Propose(cross(cur), id, alice, 5*gnot+1) })
	v, _ := Propose(cross(cur), id, alice, 5*gnot) // exactly perTx
	if v == "REVIEW" {
		testing.SetRealm(testing.NewUserRealm(owner))
		Approve(cross(cur), id, heldNo(id))
		testing.SetRealm(testing.NewUserRealm(agent))
	}
	urequire.True(t, v != "BLOCK", v)
	// 5 paid in this hour. 3 more is exactly perDay; 3 GNOT + 1 is over.
	uassert.AbortsWithMessage(t, cur, "vault: over the 24h cap", func() { Propose(cross(cur), id, alice, 3*gnot+1) })
	// the window is counted by the hour: 24 hours later the payment still
	// counts (4 more would make 9 > 8); 25 hours later it has left.
	hours(24)
	uassert.AbortsWithMessage(t, cur, "vault: over the 24h cap", func() { Propose(cross(cur), id, alice, 4*gnot) })
	hours(1)
	v, _ = Propose(cross(cur), id, alice, 4*gnot)
	urequire.True(t, v != "", "limits passed")
}

// TestDecide pins the policy on hand-made scores [ALLOW, REVIEW, BLOCK].
func TestDecide(t *testing.T) {
	plain := "\x00\x00\x00\x00\x00\x00\x00\x00"
	near := "\x00\x00\x00\x00\x00\x00\x00\x01" // bit 56
	cases := []struct {
		s    []int
		f    string
		want int
	}{
		{[]int{5, 5, 5}, plain, Block},  // three-way tie: risk first
		{[]int{1, 5, 5}, plain, Block},  // REVIEW/BLOCK tie: BLOCK
		{[]int{5, 5, 1}, plain, Review}, // ALLOW/REVIEW tie: REVIEW
		{[]int{6, 5, 1}, plain, Review}, // lead 1 < AllowMargin 2
		{[]int{7, 5, 1}, plain, Allow},  // lead 2 == AllowMargin
		{[]int{7, 5, 1}, near, Review},  // lookalike recipient
		{[]int{9, 1, 7}, plain, Allow},  // lead over the larger of the two
		{[]int{8, 1, 7}, plain, Review},
	}
	for i, c := range cases {
		uassert.Equal(t, c.want, decide(c.s, c.f), "case "+itoa(i))
	}
}

func TestRender(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	page := Render("vault/" + itoa(id))
	for _, want := range []string{"# Vault " + itoa(id), "Payment held for your review", "$help&func=Approve&id=" + itoa(id) + "&receiptNo=",
		"Paid in total (lifetime cap)", "data:image/svg+xml;base64,", alice.String(), ":vault/" + itoa(id) + "/receipt/" + itoa(n) + ")"} {
		uassert.True(t, strings.Contains(page, want), "dashboard missing "+want)
	}
	rc := Render("vault/" + itoa(id) + "/receipt/" + itoa(n))
	for _, want := range []string{"REVIEW", ".Replay(" + itoa(id) + ", " + itoa(n) + ")", "/hub.Eval(", "What would change the verdict",
		"Features that were on", WalletModelSha256} {
		uassert.True(t, strings.Contains(rc, want), "receipt missing "+want)
	}
	uassert.True(t, strings.Contains(Render(""), ":vault/"+itoa(id)+")"))
	uassert.True(t, strings.Contains(Render("vault/0"+itoa(id)), "Vault not found"))
	uassert.True(t, strings.Contains(Render("vault/"+itoa(id)+"/receipt/99"), "Receipt not found"))
}

// TestAgentChangeCancelsHeld: revoking or replacing the agent cancels the
// payment it left held for review.
func TestAgentChangeCancelsHeld(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	testing.SetRealm(testing.NewUserRealm(owner))
	RevokeAgent(cross(cur), id)
	_, _, _, _, held := Status(id)
	uassert.False(t, held)
	_, outcome, _, _, _, _, _ := ReceiptInfo(id, n)
	uassert.Equal(t, "cancelled: the agent was revoked", outcome)
	uassert.AbortsWithMessage(t, cur, "vault: nothing held for review", func() { Approve(cross(cur), id, heldNo(id)) })

	SetAgent(cross(cur), id, agent, 86400)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n = Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	testing.SetRealm(testing.NewUserRealm(owner))
	SetAgent(cross(cur), id, eve, 86400)
	_, outcome, _, _, _, _, _ = ReceiptInfo(id, n)
	uassert.Equal(t, "cancelled: the agent was replaced", outcome)
}

// TestDepositOwnerOnly: only the owner can add funds.
func TestDepositOwnerOnly(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	testing.SetRealm(testing.NewUserRealm(eve))
	testing.SetOriginSend(ugnot(gnot))
	uassert.AbortsWithMessage(t, cur, "vault: not the owner", func() { Deposit(cross(cur), id) })
	testing.SetOriginSend(nil)
	b, _, _, _, _ := Status(id)
	uassert.Equal(t, 50*gnot, b)
}

// TestAddressSpellings: the all-uppercase spelling of an address is the same
// recipient (confirmed list, recipient count, unconfirmed cap).
func TestAddressSpellings(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50) // confirmed: alice; no unconfirmed allowance
	upper := address(strings.ToUpper(alice.String()))
	testing.SetRealm(testing.NewUserRealm(agent))
	v, _ := Propose(cross(cur), id, upper, gnot/2) // would hit the unconfirmed cap if seen as new
	urequire.True(t, v != "", "accepted")
	testing.SetRealm(testing.NewUserRealm(owner))
	RemoveRecipient(cross(cur), id, upper)
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: over the 24h cap for unconfirmed recipients", func() { Propose(cross(cur), id, alice, gnot/2) })
}

// TestPaymentsPerDayCap: the 33rd payment in a window is refused.
func TestPaymentsPerDayCap(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	v := get(id)
	h := now() / 3600
	v.Week[h%168] = guard.Bucket{Hour: h, Count: MaxPaymentsPer24h, Sum: 0}
	testing.SetRealm(testing.NewUserRealm(agent))
	uassert.AbortsWithMessage(t, cur, "vault: too many payments in 24h", func() { Propose(cross(cur), id, alice, 1) })
	v.Week[h%168] = guard.Bucket{Hour: h, Count: MaxPaymentsPer24h - 1, Sum: 0}
	r, _ := Propose(cross(cur), id, alice, 1)
	urequire.True(t, r != "", "32nd accepted")
}

// TestHistoryCap: the history keeps the newest HistCap payments, each with
// its own confirmation flag.
func TestHistoryCap(cur realm, t *testing.T) {
	id := newVault(cur, t, 4, 8, 50, 0, 50)
	v := get(id)
	for i := 0; i < HistCap+6; i++ {
		to := alice
		if i%2 == 1 {
			to = bob
		}
		v.record(to, int64(i+1), now()+int64(i))
	}
	uassert.Equal(t, HistCap, len(v.Hist))
	uassert.Equal(t, HistCap, len(v.HistConf))
	uassert.Equal(t, int64(7), v.Hist[0].Amount) // payments 1..6 dropped
	for i, h := range v.Hist {
		uassert.Equal(t, h.To == alice.String(), v.HistConf[i], "flag for entry "+itoa(i))
	}
}

// TestExpiredHoldNotShownAsHeld: after ReviewTTL a hold no longer reports as
// held and the dashboard offers no Approve link.
func TestExpiredHoldNotShownAsHeld(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, n := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	uassert.True(t, strings.HasPrefix(Replay(id, n), "verdict=REVIEW "), Replay(id, n))
	_, _, _, _, held := Status(id)
	uassert.True(t, held)
	hours(24)
	_, _, _, _, held = Status(id)
	uassert.False(t, held)
	page := Render("vault/" + itoa(id))
	uassert.False(t, strings.Contains(page, "func=Approve"), page)
	uassert.True(t, strings.Contains(page, "passed its 24 hours"), page)
	uassert.True(t, strings.Contains(page, "expired without owner approval"), page)
	uassert.False(t, strings.Contains(page, "| held for review |"), page)
	// a mixed-case spelling is not a valid address and is refused
	mixed := address("G" + alice.String()[1:])
	testing.SetRealm(testing.NewUserRealm(owner))
	uassert.AbortsWithMessage(t, cur, "vault: bad address", func() { ConfirmRecipient(cross(cur), id, mixed) })
}

// TestTwoBlocksFreeze: the StrikeLimit-th BLOCK freezes the vault.
func TestTwoBlocksFreeze(cur realm, t *testing.T) {
	// BLOCK needs some history to stand out from: six ordinary daily payments
	id := newVault(cur, t, 50, 100, 200, 100, 50)
	payHistory(cur, t, id, 6, gnot)
	var amt int64
	for a := int64(1); a <= 44; a++ {
		if _, d := Preview(id, bob, a*gnot); d == "BLOCK" {
			amt = a * gnot
			break
		}
	}
	urequire.True(t, amt > 0, "a BLOCK amount exists")
	testing.SetRealm(testing.NewUserRealm(agent))
	v, _ := Propose(cross(cur), id, bob, amt)
	urequire.Equal(t, "BLOCK", v)
	_, _, strikes, frozen, _ := Status(id)
	uassert.Equal(t, 1, strikes)
	uassert.False(t, frozen)
	v, n := Propose(cross(cur), id, bob, amt)
	urequire.Equal(t, "BLOCK", v)
	_, _, strikes, frozen, _ = Status(id)
	uassert.Equal(t, 2, strikes)
	uassert.True(t, frozen)
	_, outcome, _, _, _, _, _ := ReceiptInfo(id, n)
	uassert.Equal(t, "refused; vault frozen", outcome)
	uassert.True(t, strings.HasPrefix(Replay(id, n), "verdict=BLOCK "))
	uassert.AbortsWithMessage(t, cur, "vault: frozen", func() { Propose(cross(cur), id, alice, 1) })
}

// Each proposal is one counted Use of the wallet model on the hub (the
// counterfactual and replays use the free reads), and a refused-by-limit
// proposal reverts, so it counts nothing.
func TestProposalCountsOneHubUse(cur realm, t *testing.T) {
	id := newVault(cur, t, 2, 10, 100, 2, 20)
	m := hub.ByHash(WalletModelSha256)
	n := hub.Uses(m)
	testing.SetRealm(testing.NewUserRealm(agent))
	Propose(cross(cur), id, alice, gnot)
	uassert.Equal(t, n+1, hub.Uses(m))
	uassert.AbortsWithMessage(t, cur, "vault: over the per-payment cap", func() { Propose(cross(cur), id, alice, 3*gnot) })
	uassert.Equal(t, n+1, hub.Uses(m))
}

// A fee set by the model's uploader does not stall the vault.
func TestPaidModelDoesNotStall(cur realm, t *testing.T) {
	id := newVault(cur, t, 2, 10, 100, 2, 20)
	m := hub.ByHash(WalletModelSha256)
	_, _, _, _, up, _ := hub.Info(m)
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 1)
	u := hub.Uses(m)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, _ := Propose(cross(cur), id, alice, gnot)
	uassert.Equal(t, "ALLOW", v)
	uassert.Equal(t, u, hub.Uses(m))
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 0)
}

// heldNo is the receipt number of vault id's held payment (0 when none).
func heldNo(id int) int {
	if p := get(id).pending; p != nil {
		return p.receiptNo
	}
	return 0
}

// the owner approves the payment they reviewed, by receipt: if that one
// expired and another took its place, nothing is paid
func TestApproveIsBoundToTheReceipt(cur realm, t *testing.T) {
	id := newVault(cur, t, 10, 30, 100, 10, 50)
	payHistory(cur, t, id, 6, gnot)
	hours(7)
	testing.SetRealm(testing.NewUserRealm(agent))
	v, nA := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	hours(24) // A expires (exactly ReviewTTL); same hour of day for B
	v, nB := Propose(cross(cur), id, bob, 8*gnot)
	urequire.Equal(t, "REVIEW", v)
	urequire.True(t, nA != nB)
	testing.SetRealm(testing.NewUserRealm(owner))
	before := bal(bob)
	uassert.AbortsWithMessage(t, cur, "vault: a different payment is held", func() { Approve(cross(cur), id, nA) })
	uassert.AbortsWithMessage(t, cur, "vault: a different payment is held", func() { Cancel(cross(cur), id, nA) })
	uassert.Equal(t, before, bal(bob))
	uassert.Equal(t, nB, heldNo(id))
	Approve(cross(cur), id, nB)
	uassert.Equal(t, before+8*gnot, bal(bob))
}

// the balance limit holds at the boundary and cannot be passed by an amount
// large enough to overflow the sum
func TestDepositBalanceLimitBoundary(cur realm, t *testing.T) {
	id := newVault(cur, t, 1, 1, 1, 1, 1) // balance 1 GNOT
	dep := func(n int64) {
		testing.SetRealm(testing.NewUserRealm(owner))
		testing.SetOriginSend(ugnot(n))
		Deposit(cross(cur), id)
		testing.SetOriginSend(nil)
	}
	uassert.AbortsWithMessage(t, cur, "vault: balance limit", func() { dep(9223372036854775807) })
	uassert.AbortsWithMessage(t, cur, "vault: balance limit", func() { dep(MaxAmount - gnot + 1) })
	dep(MaxAmount - gnot) // exactly at the limit
	b, _, _, _, _ := Status(id)
	uassert.Equal(t, MaxAmount, b)
	uassert.AbortsWithMessage(t, cur, "vault: balance limit", func() { dep(1) })
}
