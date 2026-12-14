package digits

import (
	"encoding/base64"
	"encoding/hex"
	"strconv"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"

	"gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
)

var alice = testutils.TestAddress("alice")

// register uploads the pinned digit net to the hub once.
func register(cur realm, t *testing.T) {
	if hub.ByHash(ModelSha256) != 0 {
		return
	}
	b, err := hex.DecodeString(digitsModel)
	urequire.NoError(t, err)
	up := hub.Begin(cross(cur), "digits", len(b), ModelSha256)
	hub.Append(cross(cur), up, b)
	hub.Finish(cross(cur), up)
}

func goldenLines() [][]string {
	var out [][]string
	for _, l := range strings.Split(digitsGolden, "\n") {
		out = append(out, strings.Split(l, " "))
	}
	return out
}

func TestUnregisteredModel(cur realm, t *testing.T) {
	g := goldenLines()[0]
	uassert.PanicsWithMessage(t, cur, "digits: model not registered", func() { Classify(g[0]) })
}

// TestClassifyGoldens: Gno == Python on all 256 golden digits.
func TestClassifyGoldens(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	register(cur, t)
	n := 0
	for _, g := range goldenLines() {
		want := "class=" + g[2] + " scores=" + g[1] + " model=" + ModelSha256
		if got := Classify(g[0]); got != want {
			t.Fatalf("vector %d: got %q want %q", n, got, want)
		}
		n++
	}
	uassert.Equal(t, 256, n)
}

func TestRecordReceiptReplay(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	register(cur, t)
	g := goldenLines()[0] // label 7
	before := Count()
	n := Record(cross(cur), strings.ToUpper(g[0]))
	uassert.Equal(t, before+1, n)
	class, scores, in, _ := Receipt(n)
	uassert.Equal(t, 7, class)
	uassert.Equal(t, g[1], scores)
	uassert.Equal(t, g[0], in) // stored lowercase
	// replay: the receipt's input gives the same class through the free query
	uassert.True(t, strings.HasPrefix(Classify(in), "class=7 "))
	page := Render("receipt/" + strconv.Itoa(n))
	uassert.True(t, strings.Contains(page, "the net read **7**"), page)
	uassert.True(t, strings.Contains(page, ".Classify(\""+g[0]+"\")"), page)
	uassert.True(t, strings.Contains(page, "data:image/svg+xml;base64,"), page)
	uassert.True(t, strings.Contains(Render(""), ":receipt/"+strconv.Itoa(n)+")"))
	uassert.True(t, strings.Contains(Render("receipt/99999"), "Receipt not found"))
	uassert.True(t, strings.Contains(Render("receipt/+"+strconv.Itoa(n)), "Receipt not found"))
	uassert.True(t, strings.Contains(Render("receipt/0"+strconv.Itoa(n)), "Receipt not found"))
}

func TestInputChecks(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	register(cur, t)
	uassert.PanicsWithMessage(t, cur, "digits: input must be 196 hex characters", func() { Classify("00") })
	uassert.AbortsWithMessage(t, cur, "gm: bad input hex", func() { Classify(strings.Repeat("zz", 98)) })
	uassert.AbortsWithMessage(t, cur, "digits: input must be 196 hex characters", func() { Record(cross(cur), "00") })
	uassert.PanicsWithMessage(t, cur, "digits: receipt not found", func() { Receipt(0) })
	uassert.PanicsWithMessage(t, cur, "digits: receipt not found", func() { Receipt(Count() + 1) })
}

// TestRingReplacesOldest: after MaxReceipts more records, the oldest is gone.
func TestRingReplacesOldest(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	register(cur, t)
	g := goldenLines()
	first := Record(cross(cur), g[1][0])
	for i := 0; i < MaxReceipts-1; i++ {
		receipts[(total)%MaxReceipts] = receipts[(first-1)%MaxReceipts] // fill cheaply
		total++
	}
	c, _, _, _ := Receipt(first) // still kept: exactly MaxReceipts receipts
	uassert.Equal(t, 2, c)
	Record(cross(cur), g[0][0])
	uassert.PanicsWithMessage(t, cur, "digits: receipt not found", func() { Receipt(first) })
	c, _, _, _ = Receipt(Count())
	uassert.Equal(t, 7, c)
}

// TestDrawInput: the SVG has one square per ink bit, at the right place.
// Bit 0 is row 0 col 0 (byte 0 = 0x01); bit 30 is row 1 col 2 (byte 3 = 0x40,
// off the diagonal so a row/column swap shows); bit 783 is row 27 col 27
// (byte 97 = 0x80). SVG squares are "M<col> <row>".
func TestDrawInput(t *testing.T) {
	in := "01000040" + strings.Repeat("00", 93) + "80"
	md := drawInput(in)
	k := strings.Index(md, "base64,")
	urequire.True(t, k >= 0, md)
	raw, err := base64.StdEncoding.DecodeString(md[k+7 : strings.LastIndex(md, ")")])
	urequire.NoError(t, err)
	d := string(raw)
	uassert.Equal(t, 3, strings.Count(d, "h1v1h-1z"), d)
	uassert.True(t, strings.Contains(d, "M0 0h1v1h-1z"), d)
	uassert.True(t, strings.Contains(d, "M2 1h1v1h-1z"), d)
	uassert.True(t, strings.Contains(d, "M27 27h1v1h-1z"), d)
}

// Gas probes: gas of one Record = GAS(TestGasRecord) - GAS(TestGasRecordBase),
// each run alone with -run.
func TestGasRecordBase(cur realm, t *testing.T) {
	register(cur, t)
	strings.Fields(digitsGolden[:400])
}

func TestGasRecord(cur realm, t *testing.T) {
	register(cur, t)
	in := strings.Fields(digitsGolden[:400])[0]
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("gasprobe")))
	Record(cross(cur), in)
}

// Record is one counted Use on the hub; Classify is a free read.
func TestRecordCountsOneHubUse(cur realm, t *testing.T) {
	register(cur, t)
	id := hub.ByHash(ModelSha256)
	in := goldenLines()[0][0]
	u := hub.Uses(id)
	Classify(in)
	uassert.Equal(t, u, hub.Uses(id))
	testing.SetRealm(testing.NewUserRealm(alice))
	Record(cross(cur), in)
	uassert.Equal(t, u+1, hub.Uses(id))
}

// A fee set by the model's uploader does not stall Record.
func TestPaidModelDoesNotStall(cur realm, t *testing.T) {
	register(cur, t)
	m := hub.ByHash(ModelSha256)
	_, _, _, _, up, _ := hub.Info(m)
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 1)
	u := hub.Uses(m)
	testing.SetRealm(testing.NewUserRealm(alice))
	g := goldenLines()[0]
	n := Record(cross(cur), g[0])
	c, _, _, _ := Receipt(n)
	uassert.Equal(t, g[2], strconv.Itoa(c))
	uassert.Equal(t, u, hub.Uses(m))
	testing.SetRealm(testing.NewUserRealm(address(up)))
	hub.SetFee(cross(cur), m, 0)
}
