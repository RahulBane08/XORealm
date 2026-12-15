package guard

import (
	"strings"
	"testing"

	"gno.land/p/nt/uassert/v0"
)

var (
	refA = ModelRef{ID: 1, SHA: strings.Repeat("a", 64)}
	refB = ModelRef{ID: 2, SHA: strings.Repeat("0123456789abcdef", 4)}
)

func TestSwitchActivationBoundary(t *testing.T) {
	s := NewSwitch(refA, 10)
	s.Propose(refB, 100)
	uassert.True(t, s.HasPending)
	uassert.Equal(t, int64(100), s.ProposedAt)
	uassert.Equal(t, int64(110), s.ActivateAt)
	uassert.True(t, s.Current(109) == refA)
	uassert.True(t, s.Current(110) == refB)
	uassert.False(t, s.Apply(109))
	uassert.True(t, s.Live == refA)
	uassert.True(t, s.Apply(110))
	uassert.True(t, s.Live == refB)
	uassert.False(t, s.HasPending)
	uassert.True(t, s.Pending == ModelRef{})
	uassert.Equal(t, int64(0), s.ActivateAt)
	uassert.False(t, s.Apply(111)) // nothing left to apply
	uassert.True(t, s.Current(10_000) == refB)
}

func TestSwitchCancel(t *testing.T) {
	s := NewSwitch(refA, 10)
	s.Propose(refB, 100)
	s.Cancel(109) // last block before activation
	uassert.False(t, s.HasPending)
	uassert.Equal(t, int64(0), s.ActivateAt)
	uassert.False(t, s.Apply(1000))
	uassert.True(t, s.Live == refA)
	mustPanic(t, "switch: nothing pending", func() { s.Cancel(1000) })

	// at the activation height it is too late to cancel
	u := NewSwitch(refA, 10)
	u.Propose(refB, 100)
	mustPanic(t, "switch: nothing pending", func() { u.Cancel(110) })
}

func TestSwitchProposeRules(t *testing.T) {
	s := NewSwitch(refA, 10)
	mustPanic(t, "switch: already live", func() { s.Propose(refA, 100) })
	s.Propose(refB, 100)
	mustPanic(t, "switch: a switch is already pending", func() { s.Propose(ModelRef{}, 105) })
	// once the pending switch is due, a new proposal applies it first
	s.Propose(ModelRef{}, 110)
	uassert.True(t, s.Live == refB)
	uassert.True(t, s.Pending == ModelRef{})
	uassert.True(t, s.HasPending) // removal is pending
	uassert.Equal(t, int64(120), s.ActivateAt)
	uassert.True(t, s.Apply(120))
	uassert.True(t, s.Live == ModelRef{})
	mustPanic(t, "switch: already live", func() { s.Propose(ModelRef{}, 121) })

	// a switch can start with no model
	n := NewSwitch(ModelRef{}, 1)
	n.Propose(refA, 5)
	uassert.True(t, n.Current(5) == ModelRef{})
	uassert.True(t, n.Current(6) == refA)
}

func TestSwitchRejects(t *testing.T) {
	mustPanic(t, "switch: bad delay", func() { NewSwitch(refA, 0) })
	mustPanic(t, "switch: bad delay", func() { NewSwitch(refA, MaxSwitchDelay+1) })
	NewSwitch(refA, MaxSwitchDelay)
	NewSwitch(refA, 1)
	bad := []ModelRef{
		{ID: 0, SHA: refA.SHA},
		{ID: -1, SHA: refA.SHA},
		{ID: 1, SHA: ""},
		{ID: 1, SHA: refA.SHA[:63]},
		{ID: 1, SHA: refA.SHA + "a"},
		{ID: 1, SHA: strings.Repeat("A", 64)},
		{ID: 1, SHA: strings.Repeat("g", 64)},
		{ID: 1, SHA: strings.Repeat("/", 64)},
		{ID: 1, SHA: strings.Repeat(":", 64)},
		{ID: 1, SHA: strings.Repeat("`", 64)},
	}
	for _, r := range bad {
		mustPanic(t, "switch: bad model ref", func() { NewSwitch(r, 1) })
		mustPanic(t, "switch: bad model ref", func() { NewSwitch(refA, 1).Propose(r, 1) })
	}
	NewSwitch(ModelRef{ID: 1, SHA: strings.Repeat("9", 64)}, 1)
	NewSwitch(ModelRef{ID: 1, SHA: strings.Repeat("f", 64)}, 1)
}
