package hub

import (
	"strconv"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
)

var (
	dana = testutils.TestAddress("dana-bench")
	erin = testutils.TestAddress("erin-bench")
)

const zero8 = "0000000000000000"

// hex16 is a distinct 8-byte input per i (the tiny models ignore it).
func hex16(i int) string {
	h := strconv.FormatInt(int64(i), 16)
	return strings.Repeat("0", 16-len(h)) + h
}

// tiny builds a 64-input, 3-class GM1 model with one mode-1 layer and zero
// weights: every class sees the same mismatches, so the class is the one
// with the lowest threshold. salt only changes the hash.
func tiny(cls, salt int) string {
	s := "GM1" + string([]byte{1}) + le16b(64) + string([]byte{1})
	s += string([]byte{2}) + le16b(64) + le16b(3) + string([]byte{1})
	for j := 0; j < 3; j++ {
		thr := 5 + salt
		if j == cls {
			thr = 0
		}
		s += le16b(thr) + strings.Repeat("\x00", 8)
	}
	return s
}

func le16b(v int) string { return string([]byte{byte(v), byte(v >> 8)}) }

var saltN int // every tiny model gets its own salt, so its own hash

// listed uploads a tiny model of class cls as who and lists it under tag.
func listed(cur realm, who address, name, tag string, cls, _ int) int {
	testing.SetRealm(testing.NewUserRealm(who))
	saltN++
	id := uploadAll(cur, name, tiny(cls, saltN), 100)
	SetListing(cross(cur), id, "T "+name, tag, "", "", "", "", 0)
	return id
}

// bench posts and seals a benchmark of tag with the given expected classes,
// all on the all-zero input, as who.
func bench(cur realm, who address, tag string, want ...int) int {
	testing.SetRealm(testing.NewUserRealm(who))
	bid := PostBenchmark(cross(cur), tag, "bench "+tag, 8, 3)
	for i, w := range want {
		AddBenchCase(cross(cur), bid, hex16(i), w)
	}
	Seal(cross(cur), bid)
	return bid
}

func TestBenchPostRules(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(dana))
	post := func(tag, title string, in, cl int) func() {
		return func() { PostBenchmark(cross(cur), tag, title, in, cl) }
	}
	uassert.AbortsWithMessage(t, cur, "hub: bad tag", post("Bad", "x", 8, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad title", post("t", "", 8, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad title", post("t", strings.Repeat("x", MaxTitle+1), 8, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad input size", post("t", "x", 0, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad input size", post("t", "x", 513, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad classes", post("t", "x", 8, 1))
	uassert.AbortsWithMessage(t, cur, "hub: bad classes", post("t", "x", 8, 4097))
	PostBenchmark(cross(cur), "t", strings.Repeat("x", MaxTitle), 512, 4096)
	PostBenchmark(cross(cur), "t", "x", 1, 2)

	// per-creator cap
	capper := testutils.TestAddress("cap-bench")
	testing.SetRealm(testing.NewUserRealm(capper))
	for i := 0; i < MaxBenchPerCreator; i++ {
		PostBenchmark(cross(cur), "t", "x", 8, 3)
	}
	uassert.AbortsWithMessage(t, cur, "hub: too many benchmarks", post("t", "x", 8, 3))
}

func TestBenchCasesAndSeal(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(dana))
	bid := PostBenchmark(cross(cur), "cases", "c", 8, 3)
	add := func(in string, w int) func() { return func() { AddBenchCase(cross(cur), bid, in, w) } }
	uassert.AbortsWithMessage(t, cur, "hub: bad expected class", add(zero8, 3))
	uassert.AbortsWithMessage(t, cur, "hub: bad expected class", add(zero8, -1))
	uassert.AbortsWithMessage(t, cur, "hub: bad input", add(zero8[:14], 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad input", add(zero8+"00", 0))
	uassert.AbortsWithMessage(t, cur, "hub: bad input", add("000000000000000g", 0))
	uassert.AbortsWithMessage(t, cur, "hub: no cases", func() { Seal(cross(cur), bid) })
	AddBenchCase(cross(cur), bid, "ABCDEF0123456789", 2)
	uassert.AbortsWithMessage(t, cur, "hub: duplicate case", add("abcdef0123456789", 1)) // same input, any case
	in, w := BenchCase(bid, 0)
	uassert.Equal(t, "abcdef0123456789", in)
	uassert.Equal(t, 2, w)

	testing.SetRealm(testing.NewUserRealm(erin))
	uassert.AbortsWithMessage(t, cur, "hub: not the creator", add(zero8, 0))
	uassert.AbortsWithMessage(t, cur, "hub: not the creator", func() { Seal(cross(cur), bid) })
	m := listed(cur, erin, "cases-m", "cases", 0, 0)
	testing.SetRealm(testing.NewUserRealm(erin))
	uassert.AbortsWithMessage(t, cur, "hub: benchmark not sealed", func() { Score(cross(cur), bid, m, 1) })

	testing.SetRealm(testing.NewUserRealm(dana))
	for i := 1; i < MaxBenchCases; i++ {
		AddBenchCase(cross(cur), bid, hex16(i), 0)
	}
	uassert.AbortsWithMessage(t, cur, "hub: too many cases", add(zero8, 0))
	Seal(cross(cur), bid)
	_, _, _, _, _, n, sealed := Benchmark(bid)
	uassert.Equal(t, MaxBenchCases, n)
	uassert.True(t, sealed)
	uassert.AbortsWithMessage(t, cur, "hub: benchmark is sealed", func() { Seal(cross(cur), bid) })
	uassert.AbortsWithMessage(t, cur, "hub: unknown benchmark", func() { Seal(cross(cur), 999999) })
	uassert.PanicsWithMessage(t, cur, "hub: unknown case", func() { BenchCase(bid, MaxBenchCases) })
	uassert.PanicsWithMessage(t, cur, "hub: unknown case", func() { BenchCase(bid, -1) })

	// a sealed benchmark cannot change, even by its creator
	testing.SetRealm(testing.NewUserRealm(dana))
	uassert.AbortsWithMessage(t, cur, "hub: benchmark is sealed", func() { AddBenchCase(cross(cur), bid, zero8, 0) })
}

func TestBenchScoreBatches(cur realm, t *testing.T) {
	m0 := listed(cur, erin, "score-0", "score", 0, 0)
	bid := bench(cur, dana, "score", 0, 1, 0) // m0 (always 0) passes cases 0 and 2
	testing.SetRealm(testing.NewUserRealm(erin))
	uassert.AbortsWithMessage(t, cur, "hub: bad batch", func() { Score(cross(cur), bid, m0, 0) })
	uassert.AbortsWithMessage(t, cur, "hub: bad batch", func() { Score(cross(cur), bid, m0, MaxBenchCases+1) })
	p, r, tot, done := Score(cross(cur), bid, m0, 2)
	uassert.Equal(t, 1, p)
	uassert.Equal(t, 2, r)
	uassert.Equal(t, 3, tot)
	uassert.False(t, done)
	uassert.Equal(t, 0, len(Leaderboard(bid, 10))) // unfinished runs are not ranked
	_, r, _, done = BenchScore(bid, m0)
	uassert.Equal(t, 2, r)
	uassert.False(t, done)                          // started, not finished
	p, r, tot, done = Score(cross(cur), bid, m0, 5) // a batch past the end is clipped
	uassert.Equal(t, 2, p)
	uassert.Equal(t, 3, r)
	uassert.True(t, done)
	uassert.AbortsWithMessage(t, cur, "hub: already scored", func() { Score(cross(cur), bid, m0, 1) })
	p, r, tot, done = BenchScore(bid, m0)
	uassert.Equal(t, 2, p)
	uassert.Equal(t, 3, r)
	uassert.True(t, done)
	p, r, tot, done = BenchScore(bid, 999999)
	uassert.Equal(t, 0, r)
	uassert.Equal(t, 3, tot)
	uassert.False(t, done)
}

func TestBenchScoreMatching(cur realm, t *testing.T) {
	bid := bench(cur, dana, "match", 0)
	other := listed(cur, erin, "match-other", "other-tag", 0, 0)
	testing.SetRealm(testing.NewUserRealm(erin))
	uassert.AbortsWithMessage(t, cur, "hub: tag mismatch", func() { Score(cross(cur), bid, other, 1) })
	testing.SetRealm(testing.NewUserRealm(erin))
	saltN++
	bare := uploadAll(cur, "match-bare", tiny(0, saltN), 100) // no listing, no tag
	uassert.AbortsWithMessage(t, cur, "hub: tag mismatch", func() { Score(cross(cur), bid, bare, 1) })
	uassert.AbortsWithMessage(t, cur, "hub: unknown model", func() { Score(cross(cur), bid, 999999, 1) })

	// same tag, wrong shape: 9-byte or 4-class benchmarks refuse a 8-byte 3-class model
	m := listed(cur, erin, "match-m", "match", 0, 2)
	testing.SetRealm(testing.NewUserRealm(dana))
	wideIn := PostBenchmark(cross(cur), "match", "w", 9, 3)
	AddBenchCase(cross(cur), wideIn, zero8+"00", 0)
	Seal(cross(cur), wideIn)
	moreCl := PostBenchmark(cross(cur), "match", "c", 8, 4)
	AddBenchCase(cross(cur), moreCl, zero8, 0)
	Seal(cross(cur), moreCl)
	uassert.AbortsWithMessage(t, cur, "hub: shape mismatch", func() { Score(cross(cur), wideIn, m, 1) })
	uassert.AbortsWithMessage(t, cur, "hub: shape mismatch", func() { Score(cross(cur), moreCl, m, 1) })
	p, _, _, done := Score(cross(cur), bid, m, 1)
	uassert.Equal(t, 1, p)
	uassert.True(t, done)
}

func TestBenchLeaderboard(cur realm, t *testing.T) {
	// cases expect 1, 1, 0: class-1 models pass 2, class-0 models pass 1
	a0 := listed(cur, erin, "lb-a0", "lb", 0, 0)
	b1 := listed(cur, erin, "lb-b1", "lb", 1, 0)
	c1 := listed(cur, erin, "lb-c1", "lb", 1, 1)
	d1 := listed(cur, erin, "lb-d1", "lb", 1, 2)
	bid := bench(cur, dana, "lb", 1, 1, 0)
	testing.SetRealm(testing.NewUserRealm(erin))
	Score(cross(cur), bid, a0, 3)
	Score(cross(cur), bid, d1, 3) // finishes before c1 and b1
	testing.SkipHeights(1)
	Score(cross(cur), bid, c1, 3)
	Score(cross(cur), bid, b1, 3) // same height as c1: the lower ID ranks higher
	lb := Leaderboard(bid, 10)
	uassert.Equal(t, 4, len(lb))
	uassert.Equal(t, d1, lb[0])
	uassert.Equal(t, b1, lb[1])
	uassert.Equal(t, c1, lb[2])
	uassert.Equal(t, a0, lb[3])
	uassert.Equal(t, 2, len(Leaderboard(bid, 2)))
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { Leaderboard(bid, 0) })
	uassert.PanicsWithMessage(t, cur, "hub: bad page", func() { Leaderboard(bid, MaxBenchModels+1) })

	// scores of another benchmark do not leak into this leaderboard
	bid2 := bench(cur, dana, "lb", 0, 0, 0) // same case count, so its runs would look finished here
	testing.SetRealm(testing.NewUserRealm(erin))
	Score(cross(cur), bid2, a0, 3)
	uassert.Equal(t, 1, len(Leaderboard(bid2, 10)))
	uassert.Equal(t, 4, len(Leaderboard(bid, 10)))

	out := Render("bench/" + strconv.Itoa(bid))
	uassert.True(t, strings.Contains(out, "## Leaderboard"))
	uassert.True(t, strings.Contains(out, "| 1 | ["+strconv.Itoa(d1)+"]"))
	uassert.True(t, strings.Contains(out, "| 2/3 | 66% |"))
	uassert.True(t, strings.Contains(out, "| 4 | ["+strconv.Itoa(a0)+"]"))
	uassert.True(t, strings.Contains(Render("benchmarks"), "bench lb"))
	uassert.True(t, strings.Contains(Render(""), ":benchmarks)"))
	uassert.Equal(t, "# Benchmark not found\n", Render("bench/999999"))
	uassert.Equal(t, "# Benchmark not found\n", Render("bench/01"))
	testing.SetRealm(testing.NewUserRealm(dana))
	open := PostBenchmark(cross(cur), "lb", "open", 8, 3)
	uassert.True(t, strings.Contains(Render("bench/"+strconv.Itoa(open)), "Not sealed yet"))
}

func TestBenchLeaderboardFull(cur realm, t *testing.T) {
	bid := bench(cur, dana, "full", 0)
	m := listed(cur, erin, "full-m", "full", 0, 0)
	// fill the per-benchmark slots directly: uploading 100 models is slow
	scoredN.Set(key(bid), MaxBenchModels)
	testing.SetRealm(testing.NewUserRealm(erin))
	uassert.AbortsWithMessage(t, cur, "hub: leaderboard full", func() { Score(cross(cur), bid, m, 1) })
	scoredN.Set(key(bid), MaxBenchModels-1)
	Score(cross(cur), bid, m, 1)
	uassert.Equal(t, MaxBenchModels, count(&scoredN, key(bid)))
}

// An unfinished run idle for more than RunTTL blocks gives up its slot when
// the benchmark is full; fresh and finished runs keep theirs.
func TestBenchStaleRunEvicted(cur realm, t *testing.T) {
	bid := bench(cur, dana, "stale", 0, 0)
	a := listed(cur, erin, "stale-a", "stale", 0, 0)
	b := listed(cur, erin, "stale-b", "stale", 0, 0)
	c := listed(cur, erin, "stale-c", "stale", 0, 0)
	e := listed(cur, erin, "stale-e", "stale", 0, 0)
	f := listed(cur, erin, "stale-f", "stale", 0, 0)
	d := listed(cur, erin, "stale-d", "stale", 0, 0)
	testing.SetRealm(testing.NewUserRealm(erin))
	Score(cross(cur), bid, c, 2) // finished
	Score(cross(cur), bid, a, 1) // open
	testing.SkipHeights(5)
	Score(cross(cur), bid, e, 1) // open, 5 blocks younger
	scoredN.Set(key(bid), MaxBenchModels)

	testing.SkipHeights(RunTTL)  // e exactly RunTTL idle: only a is stale
	Score(cross(cur), bid, f, 1) // evicts a
	_, r, _, _ := BenchScore(bid, a)
	uassert.Equal(t, 0, r)
	_, r, _, _ = BenchScore(bid, e)
	uassert.Equal(t, 1, r)
	uassert.AbortsWithMessage(t, cur, "hub: leaderboard full", func() { Score(cross(cur), bid, b, 1) })

	// e and f both stale: the oldest (e) goes, f stays
	testing.SkipHeights(RunTTL + 1)
	p, r, _, _ := Score(cross(cur), bid, b, 1)
	uassert.Equal(t, 1, p)
	uassert.Equal(t, 1, r)
	_, r, _, _ = BenchScore(bid, e)
	uassert.Equal(t, 0, r)
	_, r, _, _ = BenchScore(bid, f)
	uassert.Equal(t, 1, r)
	_, r, _, _ = BenchScore(bid, c)
	uassert.Equal(t, 2, r) // finished runs stay
	uassert.Equal(t, MaxBenchModels, count(&scoredN, key(bid)))

	// a batch refreshes a run: finish f, then nothing open is stale
	Score(cross(cur), bid, f, 1)
	Score(cross(cur), bid, b, 1)
	uassert.Equal(t, 3, len(Leaderboard(bid, 10)))
	testing.SkipHeights(RunTTL + 1)
	uassert.AbortsWithMessage(t, cur, "hub: leaderboard full", func() { Score(cross(cur), bid, d, 1) })
}
