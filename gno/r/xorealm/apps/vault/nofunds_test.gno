package vault

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

func TestNonPayableCallsRefuseFunds(cur realm, t *testing.T) {
	const msg = "vault: this call takes no ugnot"
	calls := []func(){
		func() { Create(cross(cur), agent, 1, 1, 1, 1, 1, MinLease, 0) },
		func() { ConfirmRecipient(cross(cur), 1, alice) },
		func() { RemoveRecipient(cross(cur), 1, alice) },
		func() { SetAgent(cross(cur), 1, agent, MinLease) },
		func() { RevokeAgent(cross(cur), 1) },
		func() { Freeze(cross(cur), 1) },
		func() { Unfreeze(cross(cur), 1) },
		func() { Withdraw(cross(cur), 1, 1) },
		func() { Propose(cross(cur), 1, alice, 1) },
		func() { Approve(cross(cur), 1, 1) },
		func() { Cancel(cross(cur), 1, 1) },
	}
	testing.SetRealm(testing.NewUserRealm(owner))
	testing.SetOriginSend(ugnot(1))
	for _, c := range calls {
		uassert.AbortsWithMessage(t, cur, msg, c)
	}
	testing.SetOriginSend(nil)
}
