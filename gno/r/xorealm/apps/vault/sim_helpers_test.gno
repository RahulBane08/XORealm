package vault

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"
)

// simPropose runs Propose as the current caller and checks the result
// against tools/vault_sim.py: verdict, receipt number, feature bits, model
// scores and counterfactual, all exact.
func simPropose(cur realm, t *testing.T, id int, to string, amount int64, verdict, featHex, scores, cf string, n int) {
	t.Helper()
	v, got := Propose(cross(cur), id, address(to), amount)
	uassert.Equal(t, verdict, v, "verdict for receipt "+itoa(n))
	urequire.Equal(t, n, got, "receipt number")
	_, _, _, _, f, s, c := ReceiptInfo(id, n)
	uassert.Equal(t, featHex, f, "features for receipt "+itoa(n))
	uassert.Equal(t, scores, s, "scores for receipt "+itoa(n))
	uassert.Equal(t, cf, c, "counterfactual for receipt "+itoa(n))
}

// simInvariants checks the hard limits held and the balance matches Python.
func simInvariants(t *testing.T, id int, wantBalance, wantPaid int64) {
	t.Helper()
	v := get(id)
	uassert.Equal(t, wantBalance, v.balance, "balance")
	uassert.Equal(t, wantPaid, v.LifetimePaid, "lifetime paid")
	urequire.True(t, v.LifetimePaid <= v.Lifetime, "lifetime cap held")
	_, daySum, _, _ := v.Window(now(), "")
	urequire.True(t, daySum <= v.PerDay, "24h cap held")
	urequire.True(t, v.balance >= 0, "balance non-negative")
	for _, h := range v.Hist {
		urequire.True(t, h.Amount <= v.PerTx, "per-payment cap held")
	}
}
