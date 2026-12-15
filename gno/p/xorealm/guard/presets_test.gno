package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

func TestOverBps(t *testing.T) {
	uassert.False(t, overBps(1, 1, 10000))
	uassert.True(t, overBps(2, 1, 10000))
	uassert.False(t, overBps(0, 0, 5))
	uassert.True(t, overBps(1, 0, 5))
	big := int64(1) << 62
	uassert.False(t, overBps(big, big, 10000)) // a*10000 overflows int64
	uassert.True(t, overBps(big, big, 9999))
	uassert.True(t, overBps(big+1, big, 10000))
	uassert.False(t, overBps(big, big+1, 10000))
}

func TestBreakerRecord(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1000, 0)
	uassert.Equal(t, "", b.Record(1000, T))
	uassert.Equal(t, BreakerOutflow, b.Record(1, T+1)) // recorded, then tripped
	uassert.Equal(t, int64(1001), b.WindowOut(T+1))
	uassert.Equal(t, "", b.Record(5, T+2)) // never refuses, even paused
	uassert.Equal(t, int64(1006), b.WindowOut(T+2))
	uassert.Equal(t, T+1, b.TrippedAt)
	off := NewBreaker(bWin, bStep, 0, 0)
	uassert.Equal(t, "", off.Record(MaxAmount, T))
	mustPanic(t, "breaker: amount must be positive", func() { off.Record(0, T) })
}

func newLending() *Lending {
	return NewLending(NewBreaker(bWin, bStep, 1000, 0), 500, 8000, 9000)
}

func TestLendingBorrow(t *testing.T) {
	l := newLending()
	uassert.Equal(t, Block, first(l.Borrow(501, 0, 10000, T)))
	v, r := l.Borrow(501, 0, 10000, T)
	uassert.Equal(t, LendingOverCap, r)
	v, r = l.Borrow(500, 0, 10000, T) // exactly the cap
	uassert.Equal(t, Allow, v)
	v, r = l.Borrow(499, 7501, 10000, T) // utilisation exactly 80%
	uassert.Equal(t, Allow, v)
	uassert.Equal(t, "", r)
	v, r = l.Borrow(499, 7502, 10000, T)
	uassert.Equal(t, Review, v)
	uassert.Equal(t, LendingHighUtil, r)
	v, r = l.Borrow(499, 8501, 10000, T) // exactly 90%
	uassert.Equal(t, Review, v)
	v, r = l.Borrow(499, 8502, 10000, T)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, LendingOverUtil, r)
	v, r = l.Borrow(101, 0, 100, T)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, LendingNoLiquidity, r)
	v, r = l.Borrow(100, 0, 100, T) // the whole pool: utilisation, not liquidity
	uassert.Equal(t, LendingOverUtil, r)
	uassert.Equal(t, int64(0), l.B.WindowOut(T)) // judging records nothing
	uassert.False(t, l.B.Paused)
	mustPanic(t, "preset: bad amounts", func() { l.Borrow(0, 0, 1, T) })
	mustPanic(t, "preset: bad amounts", func() { l.Borrow(1, -1, 1, T) })
	mustPanic(t, "preset: bad amounts", func() { l.Borrow(1, 0, -1, T) })
}

func first(v int, _ string) int { return v }

func TestLendingOutflowWindow(t *testing.T) {
	l := newLending()
	uassert.Equal(t, "", l.CommitBorrow(500, T))
	uassert.Equal(t, "", l.CommitBorrow(400, T))
	v, _ := l.Borrow(100, 0, 100000, T) // exactly fills the window
	uassert.Equal(t, Allow, v)
	v, r := l.Borrow(101, 0, 100000, T+1)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, BreakerOutflow, r)
	uassert.True(t, l.B.Paused)
	uassert.Equal(t, int64(900), l.B.WindowOut(T+1))
	v, r = l.Borrow(1, 0, 100000, T+2)
	uassert.Equal(t, BreakerPaused, r)

	// a refused-anyway borrow does not trip the breaker
	m := newLending()
	m.CommitBorrow(900, T)
	v, r = m.Borrow(501, 0, 100000, T)
	uassert.Equal(t, LendingOverCap, r)
	v, r = m.Borrow(200, 0, 201, T)
	uassert.Equal(t, LendingOverUtil, r)
	uassert.False(t, m.B.Paused)

	// time may not go back through Borrow either
	mustPanic(t, "breaker: time went back", func() { m.Borrow(1, 0, 100000, T-1) })
}

func TestLendingObserve(t *testing.T) {
	l := newLending()
	uassert.Equal(t, "", l.Observe(9000, 10000, T)) // exactly the limit
	uassert.Equal(t, "", l.Observe(0, 0, T))
	uassert.False(t, l.B.Paused)
	uassert.Equal(t, BreakerUtil, l.Observe(9001, 10000, T+1))
	uassert.True(t, l.B.Paused)
	uassert.Equal(t, BreakerUtil, l.B.Reason)
	uassert.Equal(t, "", l.Observe(10000, 1, T+2)) // already paused: first reason kept
	uassert.Equal(t, T+1, l.B.TrippedAt)
	n := newLending()
	uassert.Equal(t, BreakerUtil, n.Observe(1, 0, T)) // bad debt with nothing supplied
	mustPanic(t, "preset: bad amounts", func() { n.Observe(-1, 0, T) })
	mustPanic(t, "preset: bad amounts", func() { n.Observe(0, -1, T) })
}

func newPerps() *Perps { return NewPerps(NewBreaker(bWin, bStep, 1000, 500), 600, 1000) }

func TestPerpsOpen(t *testing.T) {
	p := newPerps()
	v, r := p.Open(400, 200) // exactly the review size
	uassert.Equal(t, Allow, v)
	uassert.Equal(t, "", r)
	v, r = p.Open(401, 200)
	uassert.Equal(t, Review, v)
	uassert.Equal(t, PerpsLargePosition, r)
	v, _ = p.Open(800, 200) // exactly the cap
	uassert.Equal(t, Review, v)
	v, r = p.Open(801, 200)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, PerpsOverCap, r)
	v, r = p.Open(1, 1200) // already over the cap
	uassert.Equal(t, PerpsOverCap, r)
	mustPanic(t, "preset: bad amounts", func() { p.Open(0, 0) })
	mustPanic(t, "preset: bad amounts", func() { p.Open(1, -1) })
}

func TestPerpsLiquidationBurst(t *testing.T) {
	p := newPerps()
	uassert.Equal(t, "", p.Liquidation(600, T))
	uassert.Equal(t, "", p.Liquidation(400, T+1)) // exactly the limit
	uassert.False(t, p.B.Paused)
	uassert.Equal(t, BreakerLiqBurst, p.Liquidation(1, T+2))
	uassert.True(t, p.B.Paused)
	uassert.Equal(t, BreakerLiqBurst, p.B.Reason)
	uassert.Equal(t, "", p.Liquidation(5, T+3)) // liquidations go on while paused
	uassert.Equal(t, int64(1006), p.B.WindowOut(T+3))
	_, r := p.Open(1, 0)
	uassert.Equal(t, BreakerPaused, r)

	q := newPerps()
	uassert.Equal(t, "", q.Mark(10000, T))
	uassert.Equal(t, "", q.Mark(10500, T+1))
	uassert.Equal(t, BreakerPrice, q.Mark(10501, T+2))
	_, r = q.Open(1, 0)
	uassert.Equal(t, BreakerPaused, r)
}

func newSwaps() *Swaps { return NewSwaps(NewBreaker(bWin, bStep, 1000, 500), 100, 300) }

func TestSwapsTradeSize(t *testing.T) {
	s := newSwaps()
	v, r := s.Swap(100, 10000) // exactly 1%
	uassert.Equal(t, Allow, v)
	uassert.Equal(t, "", r)
	v, r = s.Swap(101, 10000)
	uassert.Equal(t, Review, v)
	uassert.Equal(t, SwapsLargeTrade, r)
	v, _ = s.Swap(300, 10000) // exactly 3%
	uassert.Equal(t, Review, v)
	v, r = s.Swap(301, 10000)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, SwapsTooLarge, r)
	v, r = s.Swap(1, 0)
	uassert.Equal(t, Block, v)
	uassert.Equal(t, SwapsEmptyPool, r)
	big := int64(1) << 62
	v, _ = s.Swap(big/100, big) // no overflow on large reserves
	uassert.Equal(t, Allow, v)
	mustPanic(t, "preset: bad amounts", func() { s.Swap(0, 1) })
	mustPanic(t, "preset: bad amounts", func() { s.Swap(1, -1) })
}

func TestSwapsExecuted(t *testing.T) {
	s := newSwaps()
	uassert.Equal(t, "", s.Executed(600, 10000, T))
	uassert.Equal(t, "", s.Executed(400, 10500, T+1)) // both limits exactly met
	uassert.Equal(t, BreakerOutflow, s.Executed(1, 10500, T+2))
	_, r := s.Swap(1, 10000)
	uassert.Equal(t, BreakerPaused, r)

	p := newSwaps()
	uassert.Equal(t, "", p.Executed(1, 10000, T))
	uassert.Equal(t, BreakerPrice, p.Executed(1, 10501, T))
	uassert.Equal(t, BreakerPrice, p.B.Reason)

	// both limits crossed at once: the outflow reason is reported and kept
	b := newSwaps()
	b.Executed(1000, 10000, T)
	uassert.Equal(t, BreakerOutflow, b.Executed(1, 20000, T))
	uassert.Equal(t, BreakerOutflow, b.B.Reason)
}

func TestPresetRejects(t *testing.T) {
	b := NewBreaker(bWin, bStep, 1, 1)
	mustPanic(t, "preset: bad lending", func() { NewLending(nil, 1, 1, 1) })
	mustPanic(t, "preset: bad lending", func() { NewLending(b, 0, 1, 1) })
	mustPanic(t, "preset: bad bps", func() { NewLending(b, 1, 0, 1) })
	mustPanic(t, "preset: bad bps", func() { NewLending(b, 1, 2, 1) })
	mustPanic(t, "preset: bad bps", func() { NewLending(b, 1, 1, 10001) })
	NewLending(b, 1, 1, 1)
	NewLending(b, 1, 10000, 10000)
	mustPanic(t, "preset: bad perps", func() { NewPerps(nil, 1, 1) })
	mustPanic(t, "preset: bad perps", func() { NewPerps(b, 0, 1) })
	mustPanic(t, "preset: bad perps", func() { NewPerps(b, 2, 1) })
	NewPerps(b, 1, 1)
	mustPanic(t, "preset: bad swaps", func() { NewSwaps(nil, 1, 1) })
	mustPanic(t, "preset: bad bps", func() { NewSwaps(b, 0, 1) })
	mustPanic(t, "preset: bad bps", func() { NewSwaps(b, 2, 1) })
	mustPanic(t, "preset: bad bps", func() { NewSwaps(b, 1, 10001) })
	NewSwaps(b, 10000, 10000)
}
