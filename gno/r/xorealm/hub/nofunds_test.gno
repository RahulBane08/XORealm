package hub

import (
	"chain"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
)

func TestNonPayableCallsRefuseFunds(cur realm, t *testing.T) {
	const msg = "hub: this call takes no ugnot"
	sha := "0000000000000000000000000000000000000000000000000000000000000000"
	calls := []func(){
		func() { Begin(cross(cur), "m", 7, sha) },
		func() { Append(cross(cur), 1, []byte{1}) },
		func() { Finish(cross(cur), 1) },
		func() { Cancel(cross(cur), 1) },
		func() { SetListing(cross(cur), 1, "t", "tag", "d", "f", "a,b", "l", 0) },
		func() { AddTest(cross(cur), 1, "00", 0) },
		func() { SetFee(cross(cur), 1, 0) },
		func() { Withdraw(cross(cur), 1) },
		func() { PostBenchmark(cross(cur), "tag", "t", 1, 2) },
		func() { AddBenchCase(cross(cur), 1, "00", 0) },
		func() { Seal(cross(cur), 1) },
		func() { Score(cross(cur), 1, 1, 1) },
	}
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("payer")))
	testing.SetOriginSend(chain.NewCoins(chain.NewCoin("ugnot", 1)))
	for _, c := range calls {
		uassert.AbortsWithMessage(t, cur, msg, c)
	}
	// a call from another realm is not refused: coins sent with the
	// transaction went to that realm, not here
	testing.SetRealm(testing.NewCodeRealm("gno.land/r/demo/caller"))
	id := Begin(cross(cur), "fromrealm", 7, sha)
	uassert.True(t, id > 0)
	Cancel(cross(cur), id)
	testing.SetOriginSend(nil)
}
