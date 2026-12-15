package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

// Codex review round 1 (15 Dec): one test per finding that was fixed.

func TestReviewAmountsAndSaturation(t *testing.T) {
	NewBreaker(bWin, bStep, MaxBucketOut, 0)
	b := NewBreaker(bWin, bStep, MaxBucketOut-1, 0)
	mustPanic(t, "breaker: amount too large", func() { b.Out(MaxAmount+1, T) })
	mustPanic(t, "breaker: amount too large", func() { b.Record(MaxAmount+1, T) })
	mustPanic(t, "breaker: bad limit", func() { NewBreaker(bWin, bStep, MaxBucketOut+1, 0) })
	// a bucket saturates instead of wrapping
	for i := 0; i < 5; i++ {
		b.Record(MaxAmount, T)
	}
	uassert.Equal(t, int64(5)*MaxAmount, b.WindowOut(T)) // under 2^53: exact
	for i := 0; i < 10; i++ {
		b.Record(MaxAmount, T)
	}
	uassert.Equal(t, MaxBucketOut, b.WindowOut(T))
	uassert.True(t, b.Paused) // over the limit, not wrapped below it
	// saturation adds up to the ceiling exactly
	k := BreakerBucket{Out: MaxBucketOut - 5}
	addOut(&k, 5)
	uassert.Equal(t, MaxBucketOut, k.Out)
	k = BreakerBucket{Out: MaxBucketOut - 5}
	addOut(&k, 4)
	uassert.Equal(t, MaxBucketOut-1, k.Out)
}

func TestReviewClockEverywhere(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1000, 0)
	b.Out(1, T+10)
	mustPanic(t, "breaker: time went back", func() { b.Trip("x", T+9) })
	b.Trip("x", T+11)
	mustPanic(t, "breaker: time went back", func() { b.Out(1, T+10) }) // paused or not
	mustPanic(t, "breaker: time went back", func() { b.Resume(T + 10) })
	uassert.True(t, b.Paused) // a refused resume changes nothing
	b.Resume(T + 11)
	uassert.False(t, b.Paused)

	l := NewLending(NewBreaker(bWin, bStep, 1000, 0), 10, 5000, 9000)
	l.Borrow(1, 0, 100, T+10)
	mustPanic(t, "breaker: time went back", func() { l.Observe(100, 100, T+9) })

	// Record never refuses: an earlier time counts at the latest one
	p := NewPerps(NewBreaker(bWin, bStep, 1000, 500), 600, 1000)
	p.Mark(10000, T+10)
	uassert.Equal(t, "", p.Liquidation(5, T+9))
	uassert.Equal(t, int64(5), p.B.WindowOut(T+10))
	uassert.Equal(t, T+10, p.B.LastT)
}

func TestReviewHoldBounds(t *testing.T) {
	mustPanic(t, "hold: bad ttl", func() { NewHoldQueue(MaxTTL+1, 1) })
	NewHoldQueue(MaxTTL, 1)
	q := NewHoldQueue(10, 4)
	mustPanic(t, "hold: amount must be positive", func() { q.Add("a", MaxAmount+1, 0, 1) })
	mustPanic(t, "hold: bad time", func() { q.Add("a", 1, 0, -1) })
	q.Add("a", MaxAmount, 0, 2)
	mustPanic(t, "hold: time went back", func() { q.Add("b", 1, 0, 1) })
	q.Add("b", MaxAmount, 0, 2) // same time is fine
	uassert.Equal(t, 2*MaxAmount, q.LiveSum(3))
	q.Add("c", 1, 0, 0+12) // sweeps both, oldest to newest
	uassert.Equal(t, ",3", ids(q.Items))
}

func TestReviewShadowPanicNil(t *testing.T) {
	quiet := func(string) []int { panic(nil) }
	_, _, f, sh := GateShadow(Allow, fixedM(9, 0, 0), quiet, zero, nil)
	uassert.Equal(t, Allow, f)
	uassert.True(t, sh.Failed)
	uassert.Equal(t, NotRun, sh.Would)
}

func TestReviewSwitchHeight(t *testing.T) {
	s := newSwitch(tRealm, refA, 10)
	mustPanic(t, "switch: bad height", func() { s.Propose(refB, MaxSwitchHeight-9) })
	mustPanic(t, "switch: bad height", func() { s.Propose(refB, -1) })
	s.Propose(refB, MaxSwitchHeight-10)
	uassert.Equal(t, MaxSwitchHeight, s.ActivateAt)
}

func TestReviewLendingLiquidityNoWrap(t *testing.T) {
	l := NewLending(NewBreaker(bWin, bStep, 0, 0), MaxAmount, 9000, 10000)
	max := int64(9223372036854775807)
	v, r := l.Borrow(1, max, max, T) // borrowed+1 would wrap
	uassert.Equal(t, Block, v)
	uassert.Equal(t, LendingNoLiquidity, r)
	v, r = l.Borrow(1, 2, 1, T) // already over-borrowed
	uassert.Equal(t, LendingNoLiquidity, r)
}
