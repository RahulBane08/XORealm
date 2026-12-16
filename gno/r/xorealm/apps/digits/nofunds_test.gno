package digits

import (
	"chain"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
)

func TestRecordRefusesFunds(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("payer")))
	testing.SetOriginSend(chain.NewCoins(chain.NewCoin("ugnot", 1)))
	uassert.AbortsWithMessage(t, cur, "digits: this call takes no ugnot", func() { Record(cross(cur), "00") })
	testing.SetOriginSend(nil)
}
