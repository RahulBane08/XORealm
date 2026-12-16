package lending

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

// every call that takes no ugnot refuses an attached send: the coins would
// land in the realm with no balance recording them
func TestNonPayableCallsRefuseFunds(cur realm, t *testing.T) {
	reset(cur)
	const msg = "lending: this call takes no ugnot"
	calls := []func(){
		func() { Withdraw(cross(cur), 1) },
		func() { Faucet(cross(cur), 1) },
		func() { PostCollateral(cross(cur), 1) },
		func() { SetPrice(cross(cur), 1) },
		func() { SimCrash(cross(cur), 1) },
		func() { Resume(cross(cur)) },
		func() { ProposeModel(cross(cur), 1) },
		func() { CancelModel(cross(cur)) },
		func() { Borrow(cross(cur), 1) },
		func() { Approve(cross(cur), 1) },
		func() { CancelHold(cross(cur), 1) },
	}
	testing.SetRealm(testing.NewUserRealm(Council))
	testing.SetOriginSend(ugnot(1))
	for _, c := range calls {
		uassert.AbortsWithMessage(t, cur, msg, c)
	}
	testing.SetOriginSend(nil)
	// without a send the same call goes through
	Faucet(cross(cur), 1)
	// the payable calls still take ugnot
	supply(cur, Council, 1)
}
