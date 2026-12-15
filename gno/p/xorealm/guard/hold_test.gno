package guard

import (
	"testing"

	"gno.land/p/nt/uassert/v0"
)

const hTTL = int64(86400)

func ids(hs []Hold) string {
	s := ""
	for _, h := range hs {
		s += "," + string(rune('0'+h.ID))
	}
	return s
}

func TestHoldExpiryBoundary(t *testing.T) {
	q := NewHoldQueue(hTTL, 4)
	id, gone := q.Add("a", 10, 7, t0)
	uassert.Equal(t, int64(1), id)
	uassert.Equal(t, 0, len(gone))
	h, ok := q.Get(1)
	uassert.True(t, ok)
	uassert.Equal(t, "a", h.To)
	uassert.Equal(t, int64(10), h.Amount)
	uassert.Equal(t, int64(7), h.Ref)
	uassert.Equal(t, t0, h.Created)
	uassert.True(t, q.Live(h, t0+hTTL-1))
	uassert.False(t, q.Live(h, t0+hTTL))
	uassert.Equal(t, int64(10), q.LiveSum(t0+hTTL-1))
	uassert.Equal(t, int64(0), q.LiveSum(t0+hTTL))

	// approve one second before expiry works; at expiry it panics
	uassert.Equal(t, int64(1), q.Take(1, t0+hTTL-1).ID)
	_, ok = q.Get(1)
	uassert.False(t, ok)
	q.Add("b", 5, 0, t0)
	mustPanic(t, "hold: expired", func() { q.Take(2, t0+hTTL) })
	// an expired hold can still be cancelled
	uassert.Equal(t, int64(2), q.Cancel(2).ID)
	uassert.Equal(t, 0, len(q.Items))
}

func TestHoldSweepAndCap(t *testing.T) {
	q := NewHoldQueue(hTTL, 3)
	q.Add("a", 1, 0, t0)
	q.Add("b", 2, 0, t0+10)
	q.Add("c", 4, 0, t0+20)
	uassert.True(t, q.Full(t0+hTTL-1))
	mustPanic(t, "hold: queue full", func() { q.Add("d", 1, 0, t0+hTTL-1) })

	// at t0+hTTL+10 the first two have expired; the third is live
	uassert.False(t, q.Full(t0+hTTL+10))
	uassert.Equal(t, int64(4), q.LiveSum(t0+hTTL+10))
	id, gone := q.Add("d", 8, 0, t0+hTTL+10)
	uassert.Equal(t, int64(4), id) // IDs keep growing
	uassert.Equal(t, ",1,2", ids(gone))
	uassert.Equal(t, ",3,4", ids(q.Items)) // oldest first
	uassert.Equal(t, int64(12), q.LiveSum(t0+hTTL+10))

	uassert.Equal(t, ",3", ids(q.Sweep(t0+hTTL+20)))
	uassert.Equal(t, ",4", ids(q.Items))
	uassert.Equal(t, 0, len(q.Sweep(t0+hTTL+20)))
}

func TestHoldRemoveKeepsOrder(t *testing.T) {
	q := NewHoldQueue(hTTL, 4)
	q.Add("a", 1, 0, t0)
	q.Add("b", 1, 0, t0)
	q.Add("c", 1, 0, t0)
	q.Add("d", 1, 0, t0)
	uassert.Equal(t, "b", q.Take(2, t0).To)
	uassert.Equal(t, ",1,3,4", ids(q.Items))
	uassert.Equal(t, "a", q.Cancel(1).To)
	uassert.Equal(t, ",3,4", ids(q.Items))
	id, _ := q.Add("e", 1, 0, t0)
	uassert.Equal(t, int64(5), id) // a removed ID is not reused
	mustPanic(t, "hold: not found", func() { q.Take(2, t0) })
	mustPanic(t, "hold: not found", func() { q.Cancel(9) })
}

func TestHoldRejects(t *testing.T) {
	mustPanic(t, "hold: bad ttl", func() { NewHoldQueue(0, 1) })
	mustPanic(t, "hold: bad cap", func() { NewHoldQueue(1, 0) })
	mustPanic(t, "hold: bad cap", func() { NewHoldQueue(1, MaxHolds+1) })
	q := NewHoldQueue(1, MaxHolds)
	for i := 0; i < MaxHolds; i++ {
		q.Add("a", 1, 0, t0)
	}
	uassert.True(t, q.Full(t0))
	mustPanic(t, "hold: amount must be positive", func() { NewHoldQueue(1, 1).Add("a", 0, 0, t0) })
}
