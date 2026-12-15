package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

func TestTightenTable(t *testing.T) {
	want := [3][3]int{
		{Allow, Review, Block},
		{Review, Review, Block},
		{Block, Block, Block},
	}
	for r := Allow; r <= Block; r++ {
		for m := Allow; m <= Block; m++ {
			uassert.Equal(t, want[r][m], Tighten(r, m))
		}
	}
	mustPanic(t, "guard: bad verdict", func() { Tighten(-1, Allow) })
	mustPanic(t, "guard: bad verdict", func() { Tighten(Allow, -1) })
	mustPanic(t, "guard: bad verdict", func() { Tighten(3, Allow) })
	mustPanic(t, "guard: bad verdict", func() { Tighten(Allow, 3) })
}

func fixedM(s ...int) Model { return func(string) []int { return s } }

func TestGateCannotLoosen(t *testing.T) {
	// a confident ALLOW model does not lift a REVIEW rule
	sc, mv, f := Gate(Review, fixedM(9, 0, 0), zero, nil)
	uassert.Equal(t, 3, len(sc))
	uassert.Equal(t, Allow, mv)
	uassert.Equal(t, Review, f)
	// a BLOCK model tightens an ALLOW rule
	_, mv, f = Gate(Allow, fixedM(0, 0, 9), zero, nil)
	uassert.Equal(t, Block, mv)
	uassert.Equal(t, Block, f)
	// ALLOW + ALLOW stays ALLOW
	_, mv, f = Gate(Allow, fixedM(9, 0, 0), zero, nil)
	uassert.Equal(t, Allow, mv)
	uassert.Equal(t, Allow, f)
	// the default policy is Decide (lookalike veto)
	_, mv, f = Gate(Allow, fixedM(9, 0, 0), near, nil)
	uassert.Equal(t, Review, mv)
	uassert.Equal(t, Review, f)
}

func TestGateSkipsAndFailsClosed(t *testing.T) {
	calls := 0
	counting := func(string) []int { calls++; return []int{9, 0, 0} }
	sc, mv, f := Gate(Block, counting, zero, nil)
	uassert.Equal(t, 0, calls) // a BLOCK rule does not pay for a model run
	uassert.Equal(t, 0, len(sc))
	uassert.Equal(t, NotRun, mv)
	uassert.Equal(t, Block, f)

	_, mv, f = Gate(Review, nil, zero, nil)
	uassert.Equal(t, NotRun, mv)
	uassert.Equal(t, Review, f)
	_, _, f = Gate(Allow, nil, zero, nil)
	uassert.Equal(t, Allow, f)

	// malformed scores count as REVIEW
	_, mv, f = Gate(Allow, fixedM(9, 0), zero, nil)
	uassert.Equal(t, Review, mv)
	uassert.Equal(t, Review, f)
	_, _, f = Gate(Allow, fixedM(9, 0, 0, 0), zero, nil)
	uassert.Equal(t, Review, f)
	_, _, f = Gate(Review, fixedM(), zero, nil)
	uassert.Equal(t, Review, f)

	// a policy that answers outside the verdicts refuses the transaction
	loose := func([]int, string) int { return Allow - 1 }
	mustPanic(t, "guard: bad verdict", func() { Gate(Review, fixedM(9, 0, 0), zero, loose) })
	mustPanic(t, "guard: bad verdict", func() { Gate(7, fixedM(9, 0, 0), zero, nil) })
	mustPanic(t, "guard: bad verdict", func() { Gate(7, nil, zero, nil) })
	mustPanic(t, "guard: bad verdict", func() { Gate(-1, nil, zero, nil) })
	// a custom policy is used
	strict := func([]int, string) int { return Block }
	_, mv, f = Gate(Allow, fixedM(9, 0, 0), zero, strict)
	uassert.Equal(t, Block, mv)
	uassert.Equal(t, Block, f)
}

// TestGateNeverLoosens: over every rule and a grid of scores, the final
// verdict is at least the rule and at least the model's verdict.
func TestGateNeverLoosens(t *testing.T) {
	n := 0
	for r := Allow; r <= Block; r++ {
		for a := -2; a <= 4; a++ {
			for b := -2; b <= 4; b++ {
				for c := -2; c <= 4; c++ {
					for _, feat := range []string{zero, near} {
						_, mv, f := Gate(r, fixedM(a, b, c), feat, nil)
						if f < r || (mv != NotRun && f < mv) {
							t.Fatalf("rule %d scores %d,%d,%d: model %d final %d", r, a, b, c, mv, f)
						}
						n++
					}
				}
			}
		}
	}
	uassert.Equal(t, 3*7*7*7*2, n)
}
