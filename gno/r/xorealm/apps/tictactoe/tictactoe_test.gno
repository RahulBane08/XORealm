package tictactoe

import (
	"encoding/hex"
	"strconv"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"

	"gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
)

var (
	alice = testutils.TestAddress("alice")
	bob   = testutils.TestAddress("bob")
)

func publish(cur realm, t *testing.T) {
	if hub.ByHash(ModelSha256) != 0 {
		return
	}
	b, err := hex.DecodeString(tttHex)
	urequire.NoError(t, err)
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("creator")))
	up := hub.Begin(cross(cur), "tictactoe", len(b), ModelSha256)
	for i := 0; i < len(b); i += 8000 {
		j := i + 8000
		if j > len(b) {
			j = len(b)
		}
		hub.Append(cross(cur), up, b[i:j])
	}
	hub.Finish(cross(cur), up)
}

// boardOf decodes a model input back into a board.
func boardOf(t *testing.T, in string) [9]int {
	raw, err := hex.DecodeString(in)
	urequire.NoError(t, err)
	x := uint32(raw[0]) | uint32(raw[1])<<8 | uint32(raw[2])<<16
	var b [9]int
	for i := 0; i < 9; i++ {
		if x>>uint(i)&1 == 1 {
			b[i] = X
		}
		if x>>uint(9+i)&1 == 1 {
			urequire.Equal(t, Empty, b[i], "cell held by both")
			b[i] = O
		}
	}
	return b
}

// Every O-to-move position: Gno scores == Python scores, the realm's move ==
// the Python move, the move is an empty cell, and the encoder round-trips.
func TestGoldensAllPositions(cur realm, t *testing.T) {
	publish(cur, t)
	m := hub.ByHash(ModelSha256)
	rows := strings.Split(tttGolden, "\n")
	urequire.Equal(t, 2097, len(rows))
	for i, r := range rows {
		f := strings.Split(r, ":")
		b := boardOf(t, f[0])
		uassert.Equal(t, f[0], Input(b), "encoder "+strconv.Itoa(i))
		s, _ := hub.EvalHexScores(m, f[0])
		urequire.Equal(t, f[2], hub.JoinInts(s), "scores "+strconv.Itoa(i))
		mv := Pick(s, b)
		urequire.Equal(t, f[1], strconv.Itoa(mv), "move "+strconv.Itoa(i))
		urequire.Equal(t, Empty, b[mv], "AI picked an occupied cell at "+strconv.Itoa(i))
	}
}

func TestPickRules(t *testing.T) {
	var b [9]int
	uassert.Equal(t, 0, Pick([]int{1, 1, 1, 1, 1, 1, 1, 1, 1}, b)) // ties -> lowest
	uassert.Equal(t, 4, Pick([]int{1, 1, 1, 1, 5, 1, 1, 1, 5}, b))
	b[4] = X
	uassert.Equal(t, 8, Pick([]int{1, 1, 1, 1, 9, 1, 1, 1, 5}, b)) // occupied best is skipped
	b = [9]int{X, O, X, O, X, O, O, X, O}
	uassert.Equal(t, -1, Pick([]int{9, 9, 9, 9, 9, 9, 9, 9, 9}, b))
}

func TestStateOf(t *testing.T) {
	uassert.Equal(t, Playing, stateOf([9]int{}))
	uassert.Equal(t, XWon, stateOf([9]int{X, X, X, O, O, 0, 0, 0, 0}))
	uassert.Equal(t, XWon, stateOf([9]int{X, O, O, 0, X, 0, 0, 0, X}))   // diagonal
	uassert.Equal(t, OWon, stateOf([9]int{X, X, O, 0, O, X, O, 0, 0}))   // anti-diagonal
	uassert.Equal(t, OWon, stateOf([9]int{O, X, X, O, X, 0, O, 0, 0}))   // column
	uassert.Equal(t, Draw, stateOf([9]int{X, O, X, X, O, O, O, X, X}))   // full, no line
	uassert.Equal(t, XWon, stateOf([9]int{X, O, X, O, X, O, O, X, X}))   // full AND a line: a win
	uassert.Equal(t, Playing, stateOf([9]int{X, O, X, 0, 0, 0, 0, 0, 0}))
	uassert.Equal(t, XWon, stateOf([9]int{0, 0, 0, O, O, 0, X, X, X})) // an empty line is no win; look further
}

func TestMoveRules(cur realm, t *testing.T) {
	publish(cur, t)
	testing.SetRealm(testing.NewUserRealm(alice))
	g := NewGame(cross(cur))
	uassert.AbortsWithMessage(t, cur, "tictactoe: bad cell", func() { Move(cross(cur), g, 9) })
	uassert.AbortsWithMessage(t, cur, "tictactoe: bad cell", func() { Move(cross(cur), g, -1) })
	ai, st := Move(cross(cur), g, 4)
	uassert.Equal(t, "your move", st)
	urequire.True(t, ai >= 0 && ai != 4)
	uassert.AbortsWithMessage(t, cur, "tictactoe: cell taken", func() { Move(cross(cur), g, 4) })
	uassert.AbortsWithMessage(t, cur, "tictactoe: cell taken", func() { Move(cross(cur), g, ai) })
	uassert.AbortsWithMessage(t, cur, "tictactoe: unknown game", func() { Move(cross(cur), 999, 0) })
	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "tictactoe: not your game", func() { Move(cross(cur), g, 0) })
}

// playOut plays X on the lowest empty cell until the game ends and checks
// every AI reply lands on an empty cell; it returns the final state.
func playOut(cur realm, t *testing.T, first int) string {
	testing.SetRealm(testing.NewUserRealm(alice))
	g := NewGame(cross(cur))
	cell, st := first, "your move"
	for st == "your move" {
		before, _, _ := Board(g)
		ai, s := Move(cross(cur), g, cell)
		st = s
		after, _, n := Board(g)
		urequire.Equal(t, byte('X'), after[cell])
		if ai >= 0 {
			urequire.Equal(t, byte('.'), before[ai], "AI played an occupied cell")
			urequire.Equal(t, byte('O'), after[ai])
			uassert.True(t, strings.HasPrefix(Replay(g, n), "ok "), "replay of move "+strconv.Itoa(n))
		}
		cell = strings.Index(after, ".")
	}
	uassert.AbortsWithMessage(t, cur, "tictactoe: game over", func() { Move(cross(cur), g, 0) })
	return st
}

func TestPlayOutsNeverLose(cur realm, t *testing.T) {
	publish(cur, t)
	for first := 0; first < 9; first++ {
		st := playOut(cur, t, first)
		uassert.NotEqual(t, "you won", st, "opening "+strconv.Itoa(first))
	}
}

func TestReplayAndHubUses(cur realm, t *testing.T) {
	publish(cur, t)
	m := hub.ByHash(ModelSha256)
	u := hub.Uses(m)
	testing.SetRealm(testing.NewUserRealm(alice))
	g := NewGame(cross(cur))
	Move(cross(cur), g, 0)
	uassert.Equal(t, u+1, hub.Uses(m))
	uassert.True(t, strings.HasPrefix(Replay(g, 2), "ok cell="))
	// a tampered receipt is caught (a local copy: realm state is read-only here)
	stored := get(g).moves[1]
	var before [9]int
	before[0] = X
	scores, _ := hub.EvalHexScores(m, stored.input)
	rec := move{cell: stored.cell, by: O, input: stored.input, scores: append([]int{}, stored.scores...)}
	uassert.True(t, strings.HasPrefix(check(rec, before, scores), "ok "))
	rec.scores[0]++
	uassert.True(t, strings.HasPrefix(check(rec, before, scores), "MISMATCH "))
	rec.scores[0]--
	rec.cell = (rec.cell + 1) % 9
	uassert.True(t, strings.HasPrefix(check(rec, before, scores), "MISMATCH "))
	rec.cell = stored.cell
	rec.input = Input([9]int{O})
	uassert.True(t, strings.HasPrefix(check(rec, before, scores), "MISMATCH "))
	uassert.PanicsWithMessage(t, cur, "tictactoe: not an AI move", func() { Replay(g, 1) })
	uassert.PanicsWithMessage(t, cur, "tictactoe: no such move", func() { Replay(g, 3) })
	page := Render("game/" + strconv.Itoa(g))
	uassert.True(t, strings.Contains(page, "<svg") || strings.Contains(page, "data:image/svg"))
	uassert.True(t, strings.Contains(page, ".Replay("+strconv.Itoa(g)+", 2)"))
	uassert.Equal(t, "# Game not found\n", Render("game/0"+strconv.Itoa(g)))
}

// Gas probes: gas of one Move (X plays, the AI answers through hub.Use) =
// GAS(TestGasMove) - GAS(TestGasMoveBase), each run alone with -run.
func TestGasMoveBase(cur realm, t *testing.T) {
	publish(cur, t)
	testing.SetRealm(testing.NewUserRealm(alice))
	NewGame(cross(cur))
}

func TestGasMove(cur realm, t *testing.T) {
	publish(cur, t)
	testing.SetRealm(testing.NewUserRealm(alice))
	g := NewGame(cross(cur))
	Move(cross(cur), g, 4)
}

// A fee set by the model's uploader does not stall games: the move falls
// back to the free read and counts no hub use.
func TestPaidModelDoesNotStall(cur realm, t *testing.T) {
	publish(cur, t)
	m := hub.ByHash(ModelSha256)
	_, _, _, _, up, _ := hub.Info(m)
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 1)
	u := hub.Uses(m)
	testing.SetRealm(testing.NewUserRealm(alice))
	g := NewGame(cross(cur))
	ai, st := Move(cross(cur), g, 4)
	uassert.Equal(t, "your move", st)
	uassert.True(t, ai >= 0)
	uassert.Equal(t, u, hub.Uses(m))
	uassert.True(t, strings.HasPrefix(Replay(g, 2), "ok "))
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 0)
}
