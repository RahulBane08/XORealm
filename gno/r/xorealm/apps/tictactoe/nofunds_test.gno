package tictactoe

import (
	"chain"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
)

func TestCallsRefuseFunds(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("payer")))
	testing.SetOriginSend(chain.NewCoins(chain.NewCoin("ugnot", 1)))
	uassert.AbortsWithMessage(t, cur, "tictactoe: this call takes no ugnot", func() { NewGame(cross(cur)) })
	uassert.AbortsWithMessage(t, cur, "tictactoe: this call takes no ugnot", func() { Move(cross(cur), 1, 0) })
	testing.SetOriginSend(nil)
}
