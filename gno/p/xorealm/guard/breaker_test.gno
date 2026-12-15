package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

// slot-aligned clock: T is the start of a 600 s bucket
const (
	bStep = int64(600)
	bWin  = int64(3600) // 6 buckets
	T     = (t0 / bStep) * bStep
)

func mustPanic(t *testing.T, msg string, f func()) {
	t.Helper()
	defer func() {
		r := recover()
		if r == nil {
			t.Fatalf("no panic, want %q", msg)
		}
		if s, ok := r.(string); !ok || s != msg {
			t.Fatalf("panic %v, want %q", r, msg)
		}
	}()
	f()
}

func TestBreakerOutflowBoundary(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", b.Out(600, T))
	uassert.Equal(t, "", b.Out(400, T+1)) // exactly the limit is allowed
	uassert.False(t, b.Paused)
	uassert.Equal(t, BreakerOutflow, b.Out(1, T+2))
	uassert.True(t, b.Paused)
	uassert.Equal(t, BreakerOutflow, b.Reason)
	uassert.Equal(t, T+2, b.TrippedAt)
	uassert.Equal(t, int64(1000), b.WindowOut(T+2)) // the refused amount is not recorded
	uassert.Equal(t, BreakerPaused, b.Out(1, T+3))
}

func TestBreakerWindowExpiry(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", b.Out(1000, T))
	uassert.Equal(t, int64(1000), b.WindowOut(T+bWin-1)) // last second of the 6th bucket
	uassert.Equal(t, int64(0), b.WindowOut(T+bWin))      // the 7th bucket reuses the ring slot
	uassert.Equal(t, int64(1000), b.WindowOut(T+bWin-bStep))

	// a read for an earlier time does not count later buckets
	e := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", e.Out(700, T+bStep))
	uassert.Equal(t, int64(0), e.WindowOut(T))

	// one second before expiry the window is still full
	c := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", c.Out(1000, T))
	uassert.Equal(t, BreakerOutflow, c.Out(1, T+bWin-1))

	// at expiry the ring slot is cleared and refilled
	d := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", d.Out(1000, T))
	uassert.Equal(t, "", d.Out(1000, T+bWin))
	uassert.Equal(t, int64(1000), d.WindowOut(T+bWin))
	uassert.False(t, d.Paused)
}

func TestBreakerPriceBoundary(t *testing.T) {
	up := NewBreaker(bWin, bStep, 0, 500) // 5%
	uassert.Equal(t, "", up.Price(10000, T))
	uassert.Equal(t, "", up.Price(10500, T+bStep)) // exactly 5% of the low
	uassert.False(t, up.Paused)
	uassert.Equal(t, BreakerPrice, up.Price(10501, T+2*bStep))
	uassert.True(t, up.Paused)

	// a fall is measured against the low, not the high
	down := NewBreaker(bWin, bStep, 0, 500)
	uassert.Equal(t, "", down.Price(10000, T))
	uassert.Equal(t, "", down.Price(9524, T+1)) // 476/9524 = 4.998%
	uassert.Equal(t, BreakerPrice, down.Price(9523, T+2))

	// both extremes in the same bucket count
	same := NewBreaker(bWin, bStep, 0, 500)
	uassert.Equal(t, "", same.Price(10500, T))
	uassert.Equal(t, "", same.Price(10000, T))
	uassert.Equal(t, BreakerPrice, same.Price(10501, T+bStep))

	// a bucket that saw only outflow holds no price
	mixed := NewBreaker(bWin, bStep, 1000, 500)
	uassert.Equal(t, "", mixed.Out(10, T))
	uassert.Equal(t, "", mixed.Price(10000, T+bStep))
	uassert.False(t, mixed.Paused)

	// an old price falls out of the window
	old := NewBreaker(bWin, bStep, 0, 500)
	uassert.Equal(t, "", old.Price(10000, T))
	uassert.Equal(t, BreakerPrice, old.Price(11000, T+bWin-1))
	old2 := NewBreaker(bWin, bStep, 0, 500)
	uassert.Equal(t, "", old2.Price(10000, T))
	uassert.Equal(t, "", old2.Price(11000, T+bWin))

	// limits at the ends of the range do not overflow
	wide := NewBreaker(bWin, bStep, 0, MaxBreakerBps)
	uassert.Equal(t, "", wide.Price(1, T))
	uassert.Equal(t, "", wide.Price(11, T)) // +1000%
	uassert.Equal(t, BreakerPrice, wide.Price(12, T))
	top := NewBreaker(bWin, bStep, 0, MaxBreakerBps)
	uassert.Equal(t, "", top.Price(MaxPrice/11, T))
	uassert.Equal(t, BreakerPrice, top.Price(MaxPrice, T))
}

func TestBreakerDisabledRules(t *testing.T) {
	b := NewBreaker(bWin, bStep, 0, 0)
	uassert.Equal(t, "", b.Out(MaxAmount, T))
	uassert.Equal(t, "", b.Out(MaxAmount, T))
	uassert.Equal(t, "", b.Price(1, T))
	uassert.Equal(t, "", b.Price(MaxPrice, T))
	uassert.False(t, b.Paused)
}

func TestBreakerResume(t *testing.T) {
	// outflow keeps counting after a resume
	b := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", b.Out(1000, T))
	uassert.Equal(t, BreakerOutflow, b.Out(1, T))
	b.Resume(T + 1)
	uassert.False(t, b.Paused)
	uassert.Equal(t, "", b.Reason)
	uassert.Equal(t, BreakerOutflow, b.Out(1, T+2))

	// the price window restarts at the new level
	p := NewBreaker(bWin, bStep, 0, 500)
	uassert.Equal(t, "", p.Price(10000, T))
	uassert.Equal(t, BreakerPrice, p.Price(12000, T+1))
	p.Resume(T + 2)
	uassert.Equal(t, "", p.Price(12000, T+3))
	uassert.Equal(t, "", p.Price(12600, T+4))
	uassert.Equal(t, BreakerPrice, p.Price(12601, T+5))

	// a price seen while paused does not overwrite the first reason
	q := NewBreaker(bWin, bStep, 1000, 500)
	uassert.Equal(t, BreakerOutflow, q.Out(1001, T))
	uassert.Equal(t, "", q.Price(10000, T))
	uassert.Equal(t, "", q.Price(20000, T))
	uassert.Equal(t, BreakerOutflow, q.Reason)

	mustPanic(t, "breaker: not paused", func() { NewBreaker(bWin, bStep, 1, 1).Resume(T) })
}

func TestBreakerTrip(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1000, 0)
	b.Trip("council: oracle incident", T)
	uassert.True(t, b.Paused)
	uassert.Equal(t, "council: oracle incident", b.Reason)
	uassert.Equal(t, BreakerPaused, b.Out(1, T))
	mustPanic(t, "breaker: empty reason", func() { b.Trip("", T) })
}

func TestBreakerRejects(t *testing.T) {
	mustPanic(t, "breaker: bad window", func() { NewBreaker(600, 0, 1, 1) })
	mustPanic(t, "breaker: bad window", func() { NewBreaker(599, 600, 1, 1) })
	mustPanic(t, "breaker: bad window", func() { NewBreaker(0, 600, 1, 1) })
	mustPanic(t, "breaker: bad window", func() { NewBreaker(1000, 600, 1, 1) })
	mustPanic(t, "breaker: bad window", func() { NewBreaker(257, 1, 1, 1) })
	NewBreaker(256, 1, 1, 1) // MaxBreakerSlots is allowed
	NewBreaker(600, 600, 0, 0)
	mustPanic(t, "breaker: bad limit", func() { NewBreaker(bWin, bStep, -1, 1) })
	mustPanic(t, "breaker: bad limit", func() { NewBreaker(bWin, bStep, 1, -1) })
	mustPanic(t, "breaker: bad limit", func() { NewBreaker(bWin, bStep, 1, MaxBreakerBps+1) })
	b := NewBreaker(bWin, bStep, 1000, 500)
	mustPanic(t, "breaker: amount must be positive", func() { b.Out(0, T) })
	mustPanic(t, "breaker: bad price", func() { b.Price(0, T) })
	mustPanic(t, "breaker: bad price", func() { b.Price(MaxPrice+1, T) })
	uassert.Equal(t, "", b.Out(1, T+10))
	mustPanic(t, "breaker: time went back", func() { b.Out(1, T+9) })
	mustPanic(t, "breaker: time went back", func() { b.Price(1, T+9) })
	uassert.Equal(t, "", b.Out(1, T+10)) // same second is fine
}
