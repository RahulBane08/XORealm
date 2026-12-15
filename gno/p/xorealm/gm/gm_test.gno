package gm

import (
	"encoding/hex"
	"strconv"
	"strings"
	"testing"
)

// decodeHex decodes a test constant; a bad constant fails the test.
func decodeHex(t *testing.T, h string) string {
	t.Helper()
	b, err := hex.DecodeString(h)
	if err != nil {
		t.Fatalf("bad hex: %v", err)
	}
	return string(b)
}

// checkGolden evaluates every golden line and compares scores and class
// exactly. It returns the number of vectors checked.
func checkGolden(t *testing.T, modelHex, golden string) int {
	t.Helper()
	m := Parse(decodeHex(t, modelHex))
	n := 0
	for _, line := range strings.Split(golden, "\n") {
		f := strings.Split(line, " ")
		if len(f) != 3 {
			t.Fatalf("bad golden line %q", line)
		}
		scores, class := m.EvalHex(f[0])
		want := strings.Split(f[1], ",")
		if len(scores) != len(want) {
			t.Fatalf("vector %d: %d scores, want %d", n, len(scores), len(want))
		}
		for j, w := range want {
			wv, _ := strconv.Atoi(w)
			if scores[j] != wv {
				t.Fatalf("vector %d score %d: got %d want %d", n, j, scores[j], wv)
			}
		}
		wc, _ := strconv.Atoi(f[2])
		if class != wc {
			t.Fatalf("vector %d: class %d want %d", n, class, wc)
		}
		n++
	}
	return n
}

func TestGoldenWallet(t *testing.T) {
	if n := checkGolden(t, walletModel, walletGolden); n != 1300 {
		t.Fatalf("checked %d vectors, want 1300", n)
	}
}

func TestGoldenDigits(t *testing.T) {
	if n := checkGolden(t, digitsModel, digitsGolden); n != 256 {
		t.Fatalf("checked %d vectors, want 256", n)
	}
}

func TestShapeAndHash(t *testing.T) {
	raw := decodeHex(t, digitsModel)
	m := Parse(raw)
	if m.Shape() != "784-256-10" || m.InBits() != 784 || m.InBytes() != 98 || m.Classes() != 10 || m.Layers() != 2 {
		t.Fatalf("shape %s in %d/%d classes %d layers %d", m.Shape(), m.InBits(), m.InBytes(), m.Classes(), m.Layers())
	}
	if h := Hash(raw); h != "f4e70d0022fcb807bd7f4cfe4a0773cd9a63cce21757e83404822fa384208281" {
		t.Fatalf("hash %s", h)
	}
	w := Parse(decodeHex(t, walletModel))
	if w.Shape() != "64-64-3" || w.InBytes() != 8 {
		t.Fatalf("wallet shape %s", w.Shape())
	}
}

// ---- builders for hand-made models ----

type tLayer struct {
	typ, nIn, nOut, mode int
	thr                  []int
	w                    []uint64 // nOut*words
}

func le16(v int) string { return string([]byte{byte(v), byte(v >> 8)}) }

func le64(v uint64) string {
	b := make([]byte, 8)
	for i := 0; i < 8; i++ {
		b[i] = byte(v >> uint(8*i))
	}
	return string(b)
}

func encode(nInBits int, layers []tLayer) string {
	s := "GM1" + string([]byte{1}) + le16(nInBits) + string([]byte{byte(len(layers))})
	for _, L := range layers {
		s += string([]byte{byte(L.typ)}) + le16(L.nIn) + le16(L.nOut) + string([]byte{byte(L.mode)})
		words := (L.nIn + 63) / 64
		for j := 0; j < L.nOut; j++ {
			t := 0
			if j < len(L.thr) {
				t = L.thr[j]
			}
			s += le16(t & 0xffff)
			for k := 0; k < words; k++ {
				var v uint64
				if j*words+k < len(L.w) {
					v = L.w[j*words+k]
				}
				s += le64(v)
			}
		}
	}
	return s
}

func lay(nIn, nOut, mode int) tLayer { return tLayer{typ: 2, nIn: nIn, nOut: nOut, mode: mode} }

// expectPanic fails unless f panics with exactly msg.
func expectPanic(t *testing.T, name, msg string, f func()) {
	t.Helper()
	defer func() {
		r := recover()
		if r == nil {
			t.Fatalf("%s: no panic, want %q", name, msg)
		}
		if s, ok := r.(string); !ok || s != msg {
			t.Fatalf("%s: panic %v, want %q", name, r, msg)
		}
	}()
	f()
}

func TestParseRejects(t *testing.T) {
	good := encode(8, []tLayer{lay(8, 4, 0), lay(4, 3, 1)})
	Parse(good) // the base case parses

	cases := []struct {
		name, msg, b string
	}{
		{"empty", "gm: bad header", ""},
		{"short", "gm: bad header", "GM1"},
		{"magic", "gm: bad header", "GM2" + good[3:]},
		{"version", "gm: bad header", good[:3] + string([]byte{2}) + good[4:]},
		{"zero input", "gm: bad input width", encode(0, []tLayer{lay(0, 3, 1)})},
		{"wide input", "gm: bad input width", encode(MaxWidth+1, []tLayer{lay(8, 3, 1)})},
		{"zero layers", "gm: bad layer count", encode(8, nil)},
		{"too many layers", "gm: bad layer count", good[:6] + string([]byte{MaxLayers + 1}) + good[7:]},
		{"truncated header", "gm: truncated layer header", good[:10]},
		{"layer type", "gm: unsupported layer type", encode(8, []tLayer{{typ: 1, nIn: 8, nOut: 3, mode: 1}})},
		{"zero nOut", "gm: bad layer size", encode(8, []tLayer{lay(8, 0, 1)})},
		{"nOut too wide", "gm: bad layer size", good[:7] + string([]byte{2}) + le16(8) + le16(MaxWidth+1) + string([]byte{1})},
		{"nIn too wide", "gm: bad layer size", good[:7] + string([]byte{2}) + le16(MaxWidth+1) + le16(3) + string([]byte{1})},
		{"layer0 width", "gm: layer width mismatch", encode(200, []tLayer{lay(64, 2, 1)})},
		{"layer0 narrower", "gm: layer width mismatch", encode(64, []tLayer{lay(60, 2, 1)})},
		{"chain width", "gm: layer width mismatch", encode(8, []tLayer{lay(8, 64, 0), lay(60, 2, 1)})},
		{"mode 2", "gm: bad mode", encode(8, []tLayer{lay(8, 3, 2)})},
		{"mode1 not last", "gm: mode 1 must be last", encode(8, []tLayer{lay(8, 4, 1), lay(4, 3, 1)})},
		{"last mode0", "gm: last layer must be mode 1", encode(8, []tLayer{lay(8, 4, 0), lay(4, 3, 0)})},
		{"truncated layer", "gm: truncated layer", good[:len(good)-1]},
		{"trailing", "gm: trailing bytes", good + "x"},
		{"too large", "gm: model too large", good + strings.Repeat("x", MaxBytes)},
	}
	for _, c := range cases {
		b := c.b
		expectPanic(t, c.name, c.msg, func() { Parse(b) })
		expectPanic(t, c.name+" (Check)", c.msg, func() { Check(b) })
	}
}

func TestZeroInputLayerRejected(t *testing.T) {
	// the review's crash case: no inputs, one 3-neuron output layer
	expectPanic(t, "zero-width", "gm: bad input width", func() { Parse(encode(0, []tLayer{lay(0, 3, 1)})) })
	// declared input width 8 but layer of width 0
	expectPanic(t, "zero-width layer", "gm: bad layer size", func() { Parse(encode(8, []tLayer{lay(0, 3, 1)})) })
}

func TestEvalInputChecks(t *testing.T) {
	m := Parse(encode(8, []tLayer{lay(8, 4, 0), lay(4, 3, 1)}))
	expectPanic(t, "short input", "gm: bad input length", func() { m.Eval("") })
	expectPanic(t, "long input", "gm: bad input length", func() { m.Eval("ab") })
	expectPanic(t, "bad hex", "gm: bad input hex", func() { m.EvalHex("zz") })
}

// TestHandComputed pins one small net against values worked out by hand.
// Layer 1 (mode 0, nIn 4): neuron 0 w=0b0011 thr 3, neuron 1 w=0b1100 thr 2.
// Layer 2 (mode 1, nIn 2): neuron 0 w=0b01 thr 0, neuron 1 w=0b10 thr 1.
// Input 0b0011: n0 agree 4 >= 3 -> 1; n1 agree 0 < 2 -> 0; hidden = 0b01.
// Scores: n0 agree 2 - 0 = 2; n1 agree 0 - 1 = -1; class 0.
// Input 0b1100: n0 agree 0 -> 0; n1 agree 4 -> 1; hidden = 0b10.
// Scores: n0 agree 0 - 0 = 0; n1 agree 2 - 1 = 1; class 1.
// Pad bits above bit 3 of the input are ignored.
func TestHandComputed(t *testing.T) {
	m := Parse(encode(4, []tLayer{
		{typ: 2, nIn: 4, nOut: 2, mode: 0, thr: []int{3, 2}, w: []uint64{0x3, 0xc}},
		{typ: 2, nIn: 2, nOut: 2, mode: 1, thr: []int{0, 1}, w: []uint64{0x1, 0x2}},
	}))
	check := func(in byte, s0, s1, class int) {
		s, c := m.Eval(string([]byte{in}))
		if s[0] != s0 || s[1] != s1 || c != class {
			t.Fatalf("input %x: got %v class %d, want [%d %d] class %d", in, s, c, s0, s1, class)
		}
	}
	check(0x03, 2, -1, 0)
	check(0xf3, 2, -1, 0) // pad bits set
	check(0x0c, 0, 1, 1)
}

// TestTieFirstIndex: equal scores pick the lowest index.
func TestTieFirstIndex(t *testing.T) {
	m := Parse(encode(8, []tLayer{{typ: 2, nIn: 8, nOut: 3, mode: 1, thr: []int{5, 4, 4}, w: []uint64{0, 0, 0}}}))
	s, c := m.Eval(string([]byte{0}))
	if s[0] != 3 || s[1] != 4 || s[2] != 4 || c != 1 {
		t.Fatalf("got %v class %d, want [3 4 4] class 1", s, c)
	}
}

// TestSlicedPartialGroup: hidden layers on the bit-sliced path whose last
// 64-neuron group is partial (100 = 64+36, 200 = 3*64+8) must match a plain
// per-neuron reference: fire when matches >= thr; score = matches - thr.
func TestSlicedPartialGroup(t *testing.T) {
	seed := uint64(0x9e3779b97f4a7c15)
	rnd := func() uint64 {
		seed ^= seed << 13
		seed ^= seed >> 7
		seed ^= seed << 17
		return seed
	}
	mk := func(nIn, nOut, mode, lo, hi int) tLayer {
		words := (nIn + 63) / 64
		L := tLayer{typ: 2, nIn: nIn, nOut: nOut, mode: mode, thr: make([]int, nOut), w: make([]uint64, nOut*words)}
		for j := 0; j < nOut; j++ {
			L.thr[j] = lo + int(rnd()%uint64(hi-lo+1))
			for k := 0; k < words; k++ {
				L.w[j*words+k] = rnd()
			}
		}
		return L
	}
	bit := func(v []uint64, i int) uint64 { return (v[i/64] >> uint(i%64)) & 1 }
	matches := func(L tLayer, j int, x []uint64) int {
		words := (L.nIn + 63) / 64
		c := 0
		for i := 0; i < L.nIn; i++ {
			if bit(L.w[j*words:(j+1)*words], i) == bit(x, i) {
				c++
			}
		}
		return c
	}
	for _, hid := range []int{100, 200} {
		if hid <= slicePerGroup*((hid+63)/64) {
			t.Fatalf("hidden %d would not take the sliced path", hid)
		}
		L1 := mk(130, hid, 0, 55, 75)
		L2 := mk(hid, 5, 1, 0, 20)
		m := Parse(encode(130, []tLayer{L1, L2}))
		fired := 0
		for trial := 0; trial < 40; trial++ {
			in := make([]byte, 17)
			x := make([]uint64, 3)
			for i := range in {
				in[i] = byte(rnd())
			}
			for i := 0; i < 130; i++ {
				if (in[i/8]>>uint(i%8))&1 == 1 {
					x[i/64] |= uint64(1) << uint(i%64)
				}
			}
			y := make([]uint64, (hid+63)/64)
			for j := 0; j < hid; j++ {
				if matches(L1, j, x) >= L1.thr[j] {
					y[j/64] |= uint64(1) << uint(j%64)
					if j >= hid-hid%64 {
						fired++
					}
				}
			}
			best, bs := 0, 0
			s, c := m.Eval(string(in))
			for j := 0; j < 5; j++ {
				want := matches(L2, j, y) - L2.thr[j]
				if s[j] != want {
					t.Fatalf("hidden %d trial %d score %d: got %d want %d", hid, trial, j, s[j], want)
				}
				if j == 0 || want > bs {
					best, bs = j, want
				}
			}
			if c != best {
				t.Fatalf("hidden %d trial %d: class %d want %d", hid, trial, c, best)
			}
		}
		if fired == 0 {
			t.Fatalf("hidden %d: no neuron in the partial group ever fired", hid)
		}
	}
}
