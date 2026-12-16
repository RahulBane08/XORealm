package hub

import (
	"chain"
	"chain/banker"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"

	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/gm"
)

const (
	golden    = "03710e0040360000" // wallet golden vector 0 -> class 1
	appPath   = "gno.land/r/test/app"
	walletLbl = "allow,review,block"
)

var carol = testutils.TestAddress("carol-mkt")

// walletID returns the wallet model, uploading it as alice if no test has yet.
func walletID(cur realm, t *testing.T) int {
	w := raw(t, walletHex)
	if id := ByHash(gm.Hash(w)); id != 0 {
		return id
	}
	testing.SetRealm(testing.NewUserRealm(alice))
	return uploadAll(cur, "wallet-v2", w, 300)
}

// twin uploads the wallet model with one trailing-irrelevant change: a
// different hash but the same shape, as creator who.
func twin(cur realm, t *testing.T, who address, name string) int {
	b := []byte(raw(t, walletHex))
	b[len(b)-1] ^= 1 // flips one weight bit of the last layer: still a valid model
	testing.SetRealm(testing.NewUserRealm(who))
	return uploadAll(cur, name, string(b), 400)
}

func ugnot(n int64) chain.Coins { return chain.NewCoins(chain.NewCoin("ugnot", n)) }

func balance(_ realm, a address) int64 {
	return banker.NewReadonlyBanker().GetCoins(a).AmountOf("ugnot")
}

func TestListingCapsAndTags(cur realm, t *testing.T) {
	id := walletID(cur, t)
	testing.SetRealm(testing.NewUserRealm(alice))
	set := func(title, tag, desc, inFmt, labels, lic string, sup int) func() {
		return func() { SetListing(cross(cur), id, title, tag, desc, inFmt, labels, lic, sup) }
	}
	uassert.AbortsWithMessage(t, cur, "hub: bad title", set("", "wallet-risk", "", "", "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad title", set(strings.Repeat("x", MaxTitle+1), "wallet-risk", "", "", "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad tag", set("W", "Wallet", "", "", "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad tag", set("W", strings.Repeat("a", MaxTag+1), "", "", "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad description", set("W", "wallet-risk", strings.Repeat("d", MaxDesc+1), "", "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad input format", set("W", "wallet-risk", "", strings.Repeat("f", MaxInFmt+1), "", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad labels", set("W", "wallet-risk", "", "", "allow,block", "", 0)) // 2 != 3 classes
	uassert.AbortsWithMessage(t, cur, "hub: bad labels", set("W", "wallet-risk", "", "", "allow,,block", "", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad license", set("W", "wallet-risk", "", "", "", strings.Repeat("l", MaxLicense+1), 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad supersedes", set("W", "wallet-risk", "", "", "", "", id)) // not lower
	// max lengths are accepted
	SetListing(cross(cur), id, strings.Repeat("x", MaxTitle), strings.Repeat("a", MaxTag), strings.Repeat("d", MaxDesc),
		strings.Repeat("f", MaxInFmt), walletLbl, strings.Repeat("l", MaxLicense), 0)
	SetListing(cross(cur), id, "Wallet risk v2", "wallet-risk", "Scores an agent payment.", "64 bits", walletLbl, "MIT", 0)
	title, tag, _, _, labels, lic, sup := Listing(id)
	uassert.Equal(t, "Wallet risk v2", title)
	uassert.Equal(t, "wallet-risk", tag)
	uassert.Equal(t, walletLbl, labels)
	uassert.Equal(t, "MIT", lic)
	uassert.Equal(t, 0, sup)
	// the stale tag entry was removed on edit
	uassert.Equal(t, 0, len(ByTag(strings.Repeat("a", MaxTag), 0, 10)))
	got := ByTag("wallet-risk", 0, 10)
	urequire.Equal(t, 1, len(got))
	uassert.Equal(t, id, got[0])
	// a neighbouring tag does not leak into the range
	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "hub: not the creator", func() {
		SetListing(cross(cur), id, "x", "wallet", "", "", "", "", 0)
	})
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { ByTag("wallet-risk", 0, MaxPage+1) })
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { ByTag("wallet-risk", -1, 1) })
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { ByTag("wallet-risk", 0, 0) })
}

func TestSupersedesChain(cur realm, t *testing.T) {
	v1 := walletID(cur, t)
	v2 := twin(cur, t, alice, "wallet-v3")
	testing.SetRealm(testing.NewUserRealm(alice))
	SetListing(cross(cur), v2, "Wallet risk v3", "wallet-risk", "", "", "", "", v1)
	uassert.Equal(t, v2, Successor(v1))
	uassert.Equal(t, 2, len(ByTag("wallet-risk", 0, 10)))
	uassert.Equal(t, v2, ByTag("wallet-risk", 0, 10)[0]) // newest first
	uassert.Equal(t, v1, ByTag("wallet-risk", 1, 10)[0]) // offset skips
	uassert.AbortsWithMessage(t, cur, "hub: supersedes is frozen", func() {
		SetListing(cross(cur), v2, "Wallet risk v3", "wallet-risk", "", "", "", "", 0)
	})
	// editing with the same supersedes is fine
	SetListing(cross(cur), v2, "Wallet risk v3.1", "wallet-risk", "", "", "", "", v1)
	uassert.Equal(t, v2, Successor(v1))
}

func TestSupersedesRules(cur realm, t *testing.T) {
	v1 := walletID(cur, t)
	// a second successor of v1 is rejected (linear chain)
	b := []byte(raw(t, walletHex))
	b[len(b)-2] ^= 1
	testing.SetRealm(testing.NewUserRealm(alice))
	v4 := uploadAll(cur, "wallet-v4", string(b), 400)
	uassert.AbortsWithMessage(t, cur, "hub: bad supersedes", func() {
		SetListing(cross(cur), v4, "v4", "wallet-risk", "", "", "", "", v1)
	})
	// another creator's model cannot be superseded
	c := []byte(raw(t, walletHex))
	c[len(c)-3] ^= 1
	testing.SetRealm(testing.NewUserRealm(carol))
	cid := uploadAll(cur, "carol-model", string(c), 400)
	uassert.AbortsWithMessage(t, cur, "hub: bad supersedes", func() {
		SetListing(cross(cur), cid, "c", "wallet-risk", "", "", "", "", v4)
	})
	uassert.AbortsWithMessage(t, cur, "hub: bad supersedes", func() {
		SetListing(cross(cur), cid, "c", "wallet-risk", "", "", "", "", 999999)
	})
}

func TestTestsAndSelfTest(cur realm, t *testing.T) {
	id := walletID(cur, t)
	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "hub: not the creator", func() { AddTest(cross(cur), id, golden, 1) })
	testing.SetRealm(testing.NewUserRealm(alice))
	uassert.AbortsWithMessage(t, cur, "hub: bad expected class", func() { AddTest(cross(cur), id, golden, 3) })
	uassert.AbortsWithMessage(t, cur, "hub: bad expected class", func() { AddTest(cross(cur), id, golden, -1) })
	uassert.AbortsWithMessage(t, cur, "gm: bad input length", func() { AddTest(cross(cur), id, golden+"00", 1) })
	uassert.AbortsWithMessage(t, cur, "gm: bad input hex", func() { AddTest(cross(cur), id, "zz710e0040360000", 1) })
	before := Tests(id)
	AddTest(cross(cur), id, golden, 1)  // right
	AddTest(cross(cur), id, golden, 2)  // wrong on purpose
	AddTest(cross(cur), id, "03710E0040360000", 1) // upper-case hex stored lower
	uassert.Equal(t, before+3, Tests(id))
	in, exp := Test(id, before+2)
	uassert.Equal(t, golden, in)
	uassert.Equal(t, 1, exp)
	p, r := SelfTest(id, before, 3)
	uassert.Equal(t, 2, p)
	uassert.Equal(t, 3, r)
	p, r = SelfTest(id, before, 1) // only n cases run
	uassert.Equal(t, 1, p)
	uassert.Equal(t, 1, r)
	p, r = SelfTest(id, before+1, 100) // clipped
	uassert.Equal(t, 1, p)
	uassert.Equal(t, 2, r)
	p, r = SelfTest(id, before+3, 5)
	uassert.Equal(t, 0, r)
	uassert.PanicsWithMessage(t, cur, "hub: unknown test", func() { Test(id, before+3) })
	for Tests(id) < MaxTests {
		AddTest(cross(cur), id, golden, 1)
	}
	uassert.AbortsWithMessage(t, cur, "hub: too many tests", func() { AddTest(cross(cur), id, golden, 1) })
}

func TestUseFreeCountsAndRejectsSend(cur realm, t *testing.T) {
	id := walletID(cur, t)
	testing.SetRealm(testing.NewUserRealm(bob))
	n := Uses(id)
	s, k := Use(cross(cur), id, golden, 0)
	uassert.Equal(t, 1, k)
	uassert.Equal(t, 4, s[0])
	uassert.Equal(t, n+1, Uses(id))
	// sending coins to a free model is a wrong fee
	testing.SetOriginSend(ugnot(5))
	uassert.AbortsWithMessage(t, cur, "hub: wrong fee", func() { Use(cross(cur), id, golden, 0) })
	testing.SetOriginSend(nil)
	uassert.AbortsWithMessage(t, cur, "gm: bad input length", func() { Use(cross(cur), id, "00", 0) })
	uassert.Equal(t, n+1, Uses(id))
}

func TestUsePaidByUser(cur realm, t *testing.T) {
	id := walletID(cur, t)
	hubAddr := chain.PackageAddress(selfPath)
	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "hub: not the creator", func() { SetFee(cross(cur), id, 7) })
	testing.SetRealm(testing.NewUserRealm(alice))
	uassert.AbortsWithMessage(t, cur, "hub: bad fee", func() { SetFee(cross(cur), id, -1) })
	uassert.AbortsWithMessage(t, cur, "hub: bad fee", func() { SetFee(cross(cur), id, MaxFee+1) })
	SetFee(cross(cur), id, 700)
	uassert.Equal(t, int64(700), Fee(id))

	testing.SetRealm(testing.NewUserRealm(bob))
	n := Uses(id)
	uassert.AbortsWithMessage(t, cur, "hub: fee above maxFee", func() { Use(cross(cur), id, golden, 699) })
	testing.SetOriginSend(ugnot(699))
	uassert.AbortsWithMessage(t, cur, "hub: wrong fee", func() { Use(cross(cur), id, golden, 700) })
	testing.SetOriginSend(ugnot(701))
	uassert.AbortsWithMessage(t, cur, "hub: wrong fee", func() { Use(cross(cur), id, golden, 700) })
	testing.SetOriginSend(chain.NewCoins(chain.NewCoin("uatom", 700)))
	uassert.AbortsWithMessage(t, cur, "hub: send ugnot only", func() { Use(cross(cur), id, golden, 700) })
	uassert.Equal(t, n, Uses(id))

	before := balance(cur, alice)
	testing.SetOriginSend(ugnot(700))
	testing.IssueCoins(hubAddr, ugnot(700)) // what the chain does for -send
	_, k := Use(cross(cur), id, golden, 700)
	testing.SetOriginSend(nil)
	uassert.Equal(t, 1, k)
	uassert.Equal(t, n+1, Uses(id))
	uassert.Equal(t, before+700, balance(cur, alice))
}

func TestUsePaidByRealm(cur realm, t *testing.T) {
	id := walletID(cur, t)
	hubAddr := chain.PackageAddress(selfPath)
	app := chain.PackageAddress(appPath)
	testing.SetRealm(testing.NewUserRealm(alice))
	SetFee(cross(cur), id, 300)

	// a realm with no credit cannot use a paid model
	testing.SetRealm(testing.NewCodeRealm(appPath))
	uassert.AbortsWithMessage(t, cur, "hub: fee not paid", func() { Use(cross(cur), id, golden, 300) })
	uassert.AbortsWithMessage(t, cur, "hub: deposit must be a direct user call", func() { Deposit(cross(cur), app) })

	// a user prepays 500 for the app realm
	testing.SetRealm(testing.NewUserRealm(carol))
	testing.SetOriginSend(ugnot(500))
	testing.IssueCoins(hubAddr, ugnot(500))
	Deposit(cross(cur), app)
	testing.SetOriginSend(nil)
	uassert.Equal(t, int64(500), Credit(app))
	uassert.Equal(t, int64(0), Credit(carol))
	uassert.AbortsWithMessage(t, cur, "hub: send ugnot only", func() { Deposit(cross(cur), app) })

	before := balance(cur, alice)
	n := Uses(id)
	testing.SetRealm(testing.NewCodeRealm(appPath))
	Use(cross(cur), id, golden, 300)
	uassert.Equal(t, int64(200), Credit(app))
	uassert.Equal(t, before+300, balance(cur, alice))
	uassert.Equal(t, n+1, Uses(id))
	uassert.AbortsWithMessage(t, cur, "hub: fee not paid", func() { Use(cross(cur), id, golden, 300) })
	uassert.Equal(t, int64(200), Credit(app))

	// the realm withdraws what is left
	uassert.AbortsWithMessage(t, cur, "hub: credit too low", func() { Withdraw(cross(cur), 201) })
	uassert.AbortsWithMessage(t, cur, "hub: bad amount", func() { Withdraw(cross(cur), 0) })
	appBefore := balance(cur, app)
	Withdraw(cross(cur), 200)
	uassert.Equal(t, int64(0), Credit(app))
	uassert.Equal(t, appBefore+200, balance(cur, app))

	testing.SetRealm(testing.NewUserRealm(alice))
	SetFee(cross(cur), id, 0)
}

func TestRenderMarket(cur realm, t *testing.T) {
	id := walletID(cur, t)
	page := Render("model/" + itoa(id))
	uassert.True(t, strings.Contains(page, "| Tag | wallet-risk |"))
	uassert.True(t, strings.Contains(page, "| Uses | "+itoa(Uses(id))+" |"))
	uassert.True(t, strings.Contains(page, "hub.ByHash(\""+Sha256(id)+"\")"))
	uassert.True(t, strings.Contains(page, "| Superseded by |"))
	tag := Render("tag/wallet-risk")
	uassert.True(t, strings.Contains(tag, ":model/"+itoa(id)+")"))
	uassert.Equal(t, "# Tag not found\n", Render("tag/Bad"))
}

// Review fixes (Codex T8): bounded SelfTest, capped ByTag offset, settled
// credit leaves no entry, size checks before work.
func TestReviewFixes(cur realm, t *testing.T) {
	id := walletID(cur, t)
	testing.SetRealm(testing.NewUserRealm(alice))
	if Tests(id) == 0 {
		AddTest(cross(cur), id, golden, 1)
	}
	n := Tests(id)
	_, r := SelfTest(id, -100000, 100000)
	uassert.Equal(t, n, r)
	_, r = SelfTest(id, 1, 9223372036854775807)
	uassert.Equal(t, n-1, r)
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { ByTag("wallet-risk", MaxOffset+1, 1) })
	uassert.AbortsWithMessage(t, cur, "hub: bad labels", func() {
		SetListing(cross(cur), id, "W", "wallet-risk", "", "", strings.Repeat(",", MaxLabels*(MaxLabelLen+1)+1), "", 0)
	})
	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "gm: bad input length", func() { Use(cross(cur), id, golden+golden, 0) })
	// a settled payer leaves no credit entry
	payer := chain.PackageAddress("gno.land/r/test/settled")
	testing.SetOriginSend(ugnot(9))
	testing.IssueCoins(chain.PackageAddress(selfPath), ugnot(9))
	Deposit(cross(cur), payer)
	testing.SetOriginSend(nil)
	urequire.True(t, credit.Has(payer.String()))
	testing.SetRealm(testing.NewCodeRealm("gno.land/r/test/settled"))
	Withdraw(cross(cur), 9)
	uassert.False(t, credit.Has(payer.String()))
}

// the credit limit holds at the boundary and cannot be passed by an
// amount large enough to overflow the sum
func TestDepositCreditLimitBoundary(cur realm, t *testing.T) {
	who := chain.PackageAddress("gno.land/r/test/limit")
	lim := int64(MaxFee * 1000)
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("funder")))
	testing.SetOriginSend(ugnot(1))
	Deposit(cross(cur), who)
	testing.SetOriginSend(ugnot(9223372036854775807))
	uassert.AbortsWithMessage(t, cur, "hub: credit limit", func() { Deposit(cross(cur), who) })
	testing.SetOriginSend(ugnot(lim))
	uassert.AbortsWithMessage(t, cur, "hub: credit limit", func() { Deposit(cross(cur), who) })
	testing.SetOriginSend(ugnot(lim - 1)) // exactly at the limit
	Deposit(cross(cur), who)
	uassert.Equal(t, lim, Credit(who))
	testing.SetOriginSend(ugnot(1))
	uassert.AbortsWithMessage(t, cur, "hub: credit limit", func() { Deposit(cross(cur), who) })
	testing.SetOriginSend(nil)
}
