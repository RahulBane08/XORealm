package guard

import (
	"strings"
	"testing"

	"gno.land/p/nt/uassert/v0"
)

const (
	day  = int64(86400)
	t0   = int64(1_700_000_000) // a fixed clock
	big  = int64(1_000_000)     // a balance that never binds
	zero = "\x00\x00\x00\x00\x00\x00\x00\x00"
	near = "\x00\x00\x00\x00\x00\x00\x00\x01" // bit 56 set
)

func newS() *State {
	return NewState(Limits{PerTx: 100, PerDay: 300, Lifetime: 1000, NewPerDay: 150, RecipientsPerDay: 3}, t0)
}

func TestCheckOrderAndBounds(t *testing.T) {
	s := newS()
	s.Confirm("a")
	uassert.Equal(t, "amount must be positive", s.Check("a", 0, big, t0))
	uassert.Equal(t, "amount must be positive", s.Check("a", -1, big, t0))
	uassert.Equal(t, "", s.Check("a", 1, big, t0))
	uassert.Equal(t, "over the per-payment cap", s.Check("a", 101, big, t0))
	uassert.Equal(t, "", s.Check("a", 100, big, t0))
	uassert.Equal(t, "insufficient balance", s.Check("a", 100, 99, t0))
	uassert.Equal(t, "", s.Check("a", 99, 99, t0))
	// 24h cap: 250 paid, 50 more is fine, 51 is not
	s.Record("a", 100, t0)
	s.Record("a", 100, t0)
	s.Record("a", 50, t0)
	uassert.Equal(t, "", s.Check("a", 50, big, t0))
	uassert.Equal(t, "over the 24h cap", s.Check("a", 51, big, t0))
	// per-payment wins over 24h (order)
	uassert.Equal(t, "over the per-payment cap", s.Check("a", 101, big, t0))
	// the payment hour stays in the window for 24 more hours (25 buckets)
	uassert.Equal(t, "over the 24h cap", s.Check("a", 51, big, t0+24*3600))
	uassert.Equal(t, "", s.Check("a", 51, big, t0+25*3600))
}

func TestLifetimeCap(t *testing.T) {
	s := newS()
	s.Confirm("a")
	for i := int64(0); i < 9; i++ {
		s.Record("a", 100, t0+i*2*day)
	}
	uassert.Equal(t, int64(900), s.LifetimePaid)
	uassert.Equal(t, "", s.Check("a", 100, big, t0+20*day))
	s.Record("a", 1, t0+20*day)
	uassert.Equal(t, "over the lifetime cap", s.Check("a", 100, big, t0+22*day))
	uassert.Equal(t, "over the lifetime cap", s.Check("a", 100, 99, t0+22*day)) // before balance
	uassert.Equal(t, "", s.Check("a", 99, big, t0+22*day))
}

func TestUnconfirmedCapAndRecipients(t *testing.T) {
	s := newS()
	s.Confirm("a")
	s.Record("x", 100, t0) // unconfirmed when paid
	uassert.Equal(t, "", s.Check("y", 50, big, t0))
	uassert.Equal(t, "over the 24h cap for unconfirmed recipients", s.Check("y", 51, big, t0))
	uassert.Equal(t, "", s.Check("a", 100, big, t0)) // confirmed: not under that cap
	s.Record("y", 10, t0)
	// recipients: x, y, plus the candidate; a 4th distinct is refused
	uassert.Equal(t, "", s.Check("a", 10, big, t0))
	s.Record("a", 10, t0)
	uassert.Equal(t, "too many recipients in 24h", s.Check("z", 1, big, t0))
	uassert.Equal(t, "", s.Check("x", 1, big, t0))
}

func TestConfirmedPaymentsSkipUnconfirmedSum(t *testing.T) {
	s := newS()
	s.Confirm("a")
	s.Record("a", 100, t0) // confirmed when paid: not part of the unconfirmed sum
	uassert.Equal(t, "", s.Check("y", 100, big, t0))
	s.Record("y", 100, t0)
	uassert.Equal(t, "over the 24h cap for unconfirmed recipients", s.Check("y", 51, big, t0))
}

func TestPaymentsPer24hCap(t *testing.T) {
	s := NewState(Limits{PerTx: 1, PerDay: 1000, Lifetime: 1000, NewPerDay: 0, RecipientsPerDay: 3}, t0)
	s.Confirm("a")
	for i := 0; i < MaxPaymentsPer24h-1; i++ {
		s.Record("a", 1, t0)
	}
	uassert.Equal(t, "", s.Check("a", 1, big, t0))
	s.Record("a", 1, t0)
	uassert.Equal(t, "too many payments in 24h", s.Check("a", 1, big, t0))
}

func TestRecordHistoryAndRing(t *testing.T) {
	s := newS()
	s.Confirm("a")
	const n = HistCap + 5 // odd overflow: a cap off by one would leave 65
	for i := 0; i < n; i++ {
		to := "a"
		if i%2 == 1 {
			to = "b"
		}
		s.Record(to, int64(i+1), t0+int64(i))
	}
	uassert.Equal(t, HistCap, len(s.Hist))
	uassert.Equal(t, HistCap, len(s.HistConf))
	uassert.Equal(t, int64(6), s.Hist[0].Amount)
	for i, h := range s.Hist {
		uassert.Equal(t, h.To == "a", s.HistConf[i])
		uassert.Equal(t, int64(0), h.Height)
	}
	c, sum := s.WeekTotals(t0 + 100)
	uassert.Equal(t, int64(n), c)
	uassert.Equal(t, int64(n*(n+1)/2), sum)
	c, _ = s.WeekTotals(t0 + 167*3600) // last hour still in the week
	uassert.Equal(t, int64(n), c)
	c, _ = s.WeekTotals(t0 + 168*3600) // 168 hours later it is out
	uassert.Equal(t, int64(0), c)
	// the same slot one week later resets
	s.Record("a", 5, t0+168*3600)
	c, sum = s.WeekTotals(t0 + 168*3600)
	uassert.Equal(t, int64(1), c)
	uassert.Equal(t, int64(5), sum)
	b := s.Week[(t0/3600)%168]
	uassert.Equal(t, t0/3600+168, b.Hour)
}

func TestConfirmList(t *testing.T) {
	s := newS()
	for i := 0; i < MaxConfirmed; i++ {
		uassert.Equal(t, "", s.Confirm("r"+strings.Repeat("x", i)))
	}
	uassert.Equal(t, "", s.Confirm("r")) // present: no-op
	uassert.Equal(t, "too many confirmed recipients", s.Confirm("new"))
	s.Unconfirm("rx")
	uassert.False(t, s.IsConfirmed("rx"))
	uassert.Equal(t, MaxConfirmed-1, len(s.Confirmed))
	uassert.Equal(t, "rxx", s.Confirmed[1]) // order kept
	s.Unconfirm("absent")
	uassert.Equal(t, MaxConfirmed-1, len(s.Confirmed))
}

func TestDecide(t *testing.T) {
	cases := []struct {
		s    []int
		f    string
		want int
	}{
		{[]int{5, 5, 5}, zero, Block},  // three-way tie: risk first
		{[]int{5, 5, 1}, zero, Review}, // ALLOW ties REVIEW
		{[]int{1, 5, 5}, zero, Block},  // BLOCK wins a tie with REVIEW
		{[]int{6, 5, 1}, zero, Review}, // lead 1 < AllowMargin
		{[]int{7, 5, 1}, zero, Allow},  // lead 2
		{[]int{7, 1, 5}, zero, Allow},  // lead over BLOCK
		{[]int{6, 1, 5}, zero, Review},
		{[]int{9, 1, 1}, near, Review}, // lookalike never ALLOW
		{[]int{1, 1, 9}, near, Block},
	}
	for i, c := range cases {
		uassert.Equal(t, c.want, Decide(c.s, c.f), "case "+strings.Repeat("I", i+1))
	}
	uassert.Equal(t, "ALLOW", VerdictName(Allow))
	uassert.Equal(t, "REVIEW", VerdictName(Review))
	uassert.Equal(t, "BLOCK", VerdictName(Block))
}

func fixed(s ...int) Model { return func(string) []int { return s } }

func TestCounterfactualAndReplay(t *testing.T) {
	s := newS()
	uassert.Equal(t, "", s.Counterfactual(fixed(9, 1, 1), "b", 1, big, t0))
	uassert.Equal(t, "half the amount (5 ugnot) to the same recipient -> ALLOW", s.Counterfactual(fixed(9, 1, 1), "b", 10, big, t0))
	s.Confirm("a")
	uassert.Equal(t, "the same payment to confirmed recipient a -> BLOCK", s.Counterfactual(fixed(1, 1, 9), "b", 10, big, t0))
	uassert.Equal(t, "half the amount (5 ugnot) to the same recipient -> REVIEW", s.Counterfactual(fixed(5, 9, 1), "a", 10, big, t0))
	// the counterfactual really halves: a model that only ALLOWs the half
	f5 := s.Features("a", 5, 10, t0) // half of a balance of 10
	uassert.NotEqual(t, f5, s.Features("a", 10, 10, t0))
	onlyHalf := func(f string) []int {
		if f == f5 {
			return []int{9, 1, 1}
		}
		return []int{1, 1, 9}
	}
	uassert.Equal(t, "half the amount (5 ugnot) to the same recipient -> ALLOW", s.Counterfactual(onlyHalf, "a", 10, 10, t0))
	f := s.Features("a", 10, big, t0)
	uassert.Equal(t, 8, len(f))
	sc, d := Judge(fixed(9, 1, 1), f)
	uassert.Equal(t, Allow, d)
	ok, _, _ := Replay(fixed(9, 1, 1), f, sc, d)
	uassert.True(t, ok)
	ok, _, _ = Replay(fixed(9, 1, 2), f, sc, d) // same verdict, other scores
	uassert.False(t, ok)
	ok, _, _ = Replay(fixed(9, 1, 1), f, sc, Review)
	uassert.False(t, ok)
}

// Review fixes (Codex T8).
func TestNoOverflowAndNoFutureCounts(t *testing.T) {
	const maxI = int64(9223372036854775807)
	s := NewState(Limits{PerTx: MaxAmount, PerDay: MaxAmount, Lifetime: maxI, NewPerDay: MaxAmount, RecipientsPerDay: 3}, t0)
	s.Confirm("a")
	s.LifetimePaid = maxI - 5
	uassert.Equal(t, "over the lifetime cap", s.Check("a", MaxAmount, maxI, t0))
	uassert.Equal(t, "", s.Check("a", 5, big, t0))
	// a payment recorded later is not in an earlier window
	f := newS()
	f.Record("a", 1, 7200)
	c, sum, nw, r := f.Window(3600, "b")
	uassert.Equal(t, int64(0), c)
	uassert.Equal(t, int64(0), sum)
	uassert.Equal(t, int64(0), nw)
	uassert.Equal(t, 1, r)
	// a model that overwrites the caller's slice cannot fake a replay
	rec := []int{9, 1, 1}
	liar := func(string) []int { rec[0] = 8; return rec }
	ok, _, _ := Replay(liar, zero, rec, Allow)
	uassert.False(t, ok)
}
