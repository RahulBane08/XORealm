package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

func TestShadowNeverActs(t *testing.T) {
	sc, mv, f, sh := GateShadow(Allow, fixedM(9, 0, 0), fixedM(0, 0, 9), zero, nil)
	uassert.Equal(t, Allow, f)
	uassert.Equal(t, Allow, mv)
	uassert.Equal(t, 9, sc[0])
	uassert.True(t, sh.Ran)
	uassert.False(t, sh.Failed)
	uassert.Equal(t, Block, sh.Verdict)
	uassert.Equal(t, Block, sh.Would)
	uassert.Equal(t, 9, sh.Scores[2])

	// a looser shadow cannot loosen a REVIEW rule even in its "would"
	_, _, f, sh = GateShadow(Review, fixedM(0, 9, 0), fixedM(9, 0, 0), zero, nil)
	uassert.Equal(t, Review, f)
	uassert.Equal(t, Allow, sh.Verdict)
	uassert.Equal(t, Review, sh.Would)
}

func TestShadowRunsOnEveryDecision(t *testing.T) {
	calls := 0
	counting := func(string) []int { calls++; return []int{9, 0, 0} }
	_, mv, f, sh := GateShadow(Block, fixedM(9, 0, 0), counting, zero, nil)
	uassert.Equal(t, 1, calls)
	uassert.Equal(t, NotRun, mv)
	uassert.Equal(t, Block, f)
	uassert.True(t, sh.Ran)
	uassert.Equal(t, Block, sh.Would)

	// no live model: the shadow still runs
	_, _, f, sh = GateShadow(Allow, nil, counting, zero, nil)
	uassert.Equal(t, 2, calls)
	uassert.Equal(t, Allow, f)
	uassert.Equal(t, Allow, sh.Verdict)

	// no shadow attached
	_, _, _, sh = GateShadow(Allow, fixedM(9, 0, 0), nil, zero, nil)
	uassert.False(t, sh.Ran)
}

func TestShadowFailures(t *testing.T) {
	boom := func(string) []int { panic("shadow bug") }
	sc, _, f, sh := GateShadow(Allow, fixedM(9, 0, 0), boom, zero, nil)
	uassert.Equal(t, Allow, f) // the payment goes on
	uassert.Equal(t, 3, len(sc))
	uassert.True(t, sh.Failed)
	uassert.Equal(t, NotRun, sh.Verdict)
	uassert.Equal(t, NotRun, sh.Would)

	// a policy that panics on the shadow is a shadow failure too
	loose := func(s []int, feat string) int {
		if s[0] == 1 {
			return 9
		}
		return Decide(s, feat)
	}
	_, _, f, sh = GateShadow(Allow, fixedM(9, 0, 0), fixedM(1, 0, 0), zero, loose)
	uassert.Equal(t, Allow, f)
	uassert.True(t, sh.Failed)

	// malformed shadow scores count as REVIEW
	_, _, _, sh = GateShadow(Allow, fixedM(9, 0, 0), fixedM(9, 0), zero, nil)
	uassert.False(t, sh.Failed)
	uassert.Equal(t, Review, sh.Verdict)
	uassert.Equal(t, Review, sh.Would)
	uassert.Equal(t, 2, len(sh.Scores))
	_, _, _, sh = GateShadow(Allow, fixedM(9, 0, 0), fixedM(9, 0, 0, 0), zero, nil)
	uassert.Equal(t, Review, sh.Verdict)

	// the custom policy applies to the shadow
	strict := func([]int, string) int { return Block }
	_, _, f, sh = GateShadow(Allow, nil, fixedM(9, 0, 0), zero, strict)
	uassert.Equal(t, Allow, f)
	uassert.Equal(t, Block, sh.Verdict)
}

func TestShadowCopiesScores(t *testing.T) {
	buf := []int{9, 0, 0}
	live := func(string) []int { return buf }
	shadow := func(string) []int { buf[0], buf[2] = 0, 9; return buf }
	sc, mv, f, sh := GateShadow(Allow, live, shadow, zero, nil)
	uassert.Equal(t, 9, sc[0])
	uassert.Equal(t, 0, sc[2])
	uassert.Equal(t, Allow, mv)
	uassert.Equal(t, Allow, f)
	uassert.Equal(t, Block, sh.Verdict)
	buf[2] = 5 // the receipt's copy does not change later either
	uassert.Equal(t, 9, sh.Scores[2])
}

func TestShadowTally(t *testing.T) {
	var tl ShadowTally
	tl.Add(Allow, ShadowRun{})                                        // no shadow: ignored
	tl.Add(Allow, ShadowRun{Ran: true, Would: Allow})                 // agree
	tl.Add(Allow, ShadowRun{Ran: true, Would: Review})                // stricter
	tl.Add(Allow, ShadowRun{Ran: true, Would: Block})                 // stricter
	tl.Add(Block, ShadowRun{Ran: true, Would: Review})                // looser
	tl.Add(Review, ShadowRun{Ran: true, Failed: true, Would: NotRun}) // failed
	uassert.Equal(t, int64(5), tl.N)
	uassert.Equal(t, int64(1), tl.Agree)
	uassert.Equal(t, int64(2), tl.Stricter)
	uassert.Equal(t, int64(1), tl.Looser)
	uassert.Equal(t, int64(1), tl.Failed)
}

// TestShadowGrid: over a grid of live and shadow scores, the final verdict
// and live scores equal Gate's without the shadow.
func TestShadowGrid(t *testing.T) {
	n := 0
	for r := Allow; r <= Block; r++ {
		for a := 0; a <= 3; a++ {
			for c := 0; c <= 3; c++ {
				for sa := 0; sa <= 3; sa++ {
					for sc2 := 0; sc2 <= 3; sc2++ {
						live, sh := fixedM(a, 1, c), fixedM(sa, 1, sc2)
						s1, m1, f1 := Gate(r, live, zero, nil)
						s2, m2, f2, run := GateShadow(r, live, sh, zero, nil)
						if f1 != f2 || m1 != m2 || len(s1) != len(s2) {
							t.Fatalf("rule %d live %d,%d shadow %d,%d: %d/%d vs %d/%d", r, a, c, sa, sc2, m1, f1, m2, f2)
						}
						if run.Would != Tighten(r, run.Verdict) {
							t.Fatalf("would %d verdict %d rule %d", run.Would, run.Verdict, r)
						}
						n++
					}
				}
			}
		}
	}
	uassert.Equal(t, 3*4*4*4*4, n)
}
