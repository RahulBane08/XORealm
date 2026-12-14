package gm

import "testing"

// Gas probes. tools/gas_gm.py runs these and asserts the eval budgets:
// eval gas = (GAS of an N-eval test - GAS of its base test) / N.
// Each base test does the same setup (parse + input decode) with no Eval.

func gasSetup(t *testing.T, modelHex, golden string) (*Model, string) {
	m := Parse(decodeHex(t, modelHex))
	in := ""
	for i := 0; i < len(golden); i++ {
		if golden[i] == ' ' {
			in = decodeHex(t, golden[:i])
			break
		}
	}
	return m, in
}

func TestGasWalletBase(t *testing.T) { gasSetup(t, walletModel, walletGolden) }

func TestGasWalletEval100(t *testing.T) {
	m, in := gasSetup(t, walletModel, walletGolden)
	for i := 0; i < 100; i++ {
		m.Eval(in)
	}
}

func TestGasDigitsBase(t *testing.T) { gasSetup(t, digitsModel, digitsGolden) }

func TestGasDigitsEval10(t *testing.T) {
	m, in := gasSetup(t, digitsModel, digitsGolden)
	for i := 0; i < 10; i++ {
		m.Eval(in)
	}
}
