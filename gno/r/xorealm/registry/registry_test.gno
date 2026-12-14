package registry

import (
	"encoding/hex"
	"strconv"
	"strings"
	"testing"

	"gno.land/p/nt/testutils/v0"
	"gno.land/p/nt/uassert/v0"
	"gno.land/p/nt/urequire/v0"

	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/gm"
)

var (
	alice = testutils.TestAddress("alice")
	bob   = testutils.TestAddress("bob")
)

func raw(t *testing.T, h string) string {
	b, err := hex.DecodeString(h)
	urequire.NoError(t, err)
	return string(b)
}

// uploadAll runs Begin, Append in chunks of size n, and Finish as the current user.
func uploadAll(cur realm, name, b string, n int) int {
	up := Begin(cross(cur), name, len(b), gm.Hash(b))
	for i := 0; i < len(b); i += n {
		j := i + n
		if j > len(b) {
			j = len(b)
		}
		Append(cross(cur), up, []byte(b[i:j]))
	}
	return Finish(cross(cur), up)
}

func TestUploadEvalVerify(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	w := raw(t, walletHex)
	id := uploadAll(cur, "wallet-v2", w, 300) // 689 bytes -> 3 chunks
	urequire.True(t, Exists(id))
	name, sha, n, shape, up, _ := Info(id)
	uassert.Equal(t, "wallet-v2", name)
	uassert.Equal(t, gm.Hash(w), sha)
	uassert.Equal(t, 689, n)
	uassert.Equal(t, "64-64-3", shape)
	uassert.Equal(t, alice.String(), up)
	uassert.Equal(t, id, ByHash(sha))
	uassert.Equal(t, 0, ByHash(strings.Repeat("0", 64)))
	uassert.True(t, Verify(id))
	uassert.Equal(t, walletHex, Raw(id))
	uassert.Equal(t, 8, InBytes(id))
	// first wallet golden vector
	uassert.Equal(t, "class=1 scores=4,5,-7 model="+sha, Eval(id, "03710e0040360000"))
	s, k := EvalBytes(id, raw(t, "03710e0040360000"))
	uassert.Equal(t, 1, k)
	uassert.Equal(t, 4, s[0])
}

func TestDigitsUpload(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(bob))
	d := raw(t, digitsHex)
	id := uploadAll(cur, "digits-784-256-10", d, 16384) // 27,495 bytes -> 2 chunks
	_, sha, _, shape, _, _ := Info(id)
	uassert.Equal(t, "f4e70d0022fcb807bd7f4cfe4a0773cd9a63cce21757e83404822fa384208281", sha)
	uassert.Equal(t, "784-256-10", shape)
	// first digit golden vector: label 7
	in := "00000000000000000000000000000000000000000000000000380000c0ff1f00c0ff030000180000800100000c0000e000000006000070000000030000300000800100001c0000e00000000600003000008003000038000080030000180000000000"
	uassert.Equal(t, "class=7 scores=2,-17,17,27,-5,-12,-35,44,-1,13 model="+sha, Eval(id, in))
}

func TestFinishRejects(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	// w: a valid model not registered yet (first neuron's threshold changed)
	w0 := raw(t, walletHex)
	w := w0[:13] + string([]byte{w0[13] ^ 1}) + w0[14:]

	// declared hash differs from the bytes (one bit flipped in the model)
	bad := w[:100] + string([]byte{w[100] ^ 1}) + w[101:]
	up := Begin(cross(cur), "tampered", len(bad), gm.Hash(w))
	Append(cross(cur), up, []byte(bad))
	uassert.AbortsWithMessage(t, cur, "registry: hash mismatch", func() { Finish(cross(cur), up) })
	Cancel(cross(cur), up)

	// correct hash, malformed model: layer 0 width 64 but input width 63
	mal := w[:4] + string([]byte{63, 0}) + w[6:]
	up = Begin(cross(cur), "malformed", len(mal), gm.Hash(mal))
	Append(cross(cur), up, []byte(mal))
	uassert.AbortsWithMessage(t, cur, "gm: layer width mismatch", func() { Finish(cross(cur), up) })

	// incomplete
	Cancel(cross(cur), up)
	uassert.PanicsWithMessage(t, cur, "registry: unknown upload", func() { UploadStatus(up) })
	up = Begin(cross(cur), "short", len(w), gm.Hash(w)+"")
	Append(cross(cur), up, []byte(w[:10]))
	got, total, who := UploadStatus(up)
	uassert.Equal(t, 10, got)
	uassert.Equal(t, len(w), total)
	uassert.Equal(t, alice.String(), who)
	uassert.AbortsWithMessage(t, cur, "registry: upload incomplete", func() { Finish(cross(cur), up) })
	uassert.AbortsWithMessage(t, cur, "registry: upload exceeds declared size", func() { Append(cross(cur), up, []byte(w)) })
	uassert.AbortsWithMessage(t, cur, "registry: empty chunk", func() { Append(cross(cur), up, []byte{}) })
	Cancel(cross(cur), up)
}

func TestAuthAndImmutability(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	b := "GM1" + string([]byte{1, 8, 0, 1, 2, 8, 0, 1, 0, 1}) + string([]byte{0, 0}) + strings.Repeat("\x00", 8)
	up := Begin(cross(cur), "tiny", len(b), gm.Hash(b))

	testing.SetRealm(testing.NewUserRealm(bob))
	uassert.AbortsWithMessage(t, cur, "registry: not the uploader", func() { Append(cross(cur), up, []byte(b)) })
	uassert.AbortsWithMessage(t, cur, "registry: not the uploader", func() { Finish(cross(cur), up) })
	uassert.AbortsWithMessage(t, cur, "registry: not the uploader", func() { Cancel(cross(cur), up) })

	testing.SetRealm(testing.NewUserRealm(alice))
	Append(cross(cur), up, []byte(b))
	id := Finish(cross(cur), up)
	uassert.Equal(t, "8-1", func() string { _, _, _, s, _, _ := Info(id); return s }())

	// a finished model has no upload to write to, and its hash cannot be registered again
	uassert.AbortsWithMessage(t, cur, "registry: unknown upload", func() { Append(cross(cur), up, []byte("x")) })
	uassert.AbortsWithMessage(t, cur, "registry: model already registered", func() { Begin(cross(cur), "again", len(b), gm.Hash(b)) })
	uassert.True(t, Verify(id))
}

func TestBeginRejects(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("carol")))
	sha := strings.Repeat("ab", 32)
	uassert.AbortsWithMessage(t, cur, "registry: bad name", func() { Begin(cross(cur), "", 100, sha) })
	uassert.AbortsWithMessage(t, cur, "registry: bad name", func() { Begin(cross(cur), "Bad Name", 100, sha) })
	uassert.AbortsWithMessage(t, cur, "registry: bad size", func() { Begin(cross(cur), "m", 6, sha) })
	uassert.AbortsWithMessage(t, cur, "registry: bad size", func() { Begin(cross(cur), "m", gm.MaxBytes+1, sha) })
	uassert.AbortsWithMessage(t, cur, "registry: bad sha256", func() { Begin(cross(cur), "m", 100, strings.ToUpper(sha)) })
	Begin(cross(cur), "m1", 100, sha)
	Begin(cross(cur), "m2", 100, sha)
	uassert.AbortsWithMessage(t, cur, "registry: too many open uploads", func() { Begin(cross(cur), "m3", 100, sha) })
	uassert.PanicsWithMessage(t, cur, "registry: unknown model", func() { Eval(9999, "00") })
}

func TestRender(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	w := raw(t, walletHex)
	id := ByHash(gm.Hash(w))
	if id == 0 {
		id = uploadAll(cur, "wallet-v2", w, 689)
	}
	home := Render("")
	uassert.True(t, strings.Contains(home, "wallet\\-v2"), home) // sanitize escapes "-"
	page := Render("model/" + itoa(id))
	uassert.True(t, strings.Contains(page, "64-64-3"), page)
	uassert.True(t, strings.Contains(page, ".Eval("+itoa(id)+", "), page)
	uassert.True(t, strings.Contains(Render("model/999"), "Model not found"))
	uassert.True(t, strings.Contains(Render("model/+"+itoa(id)), "Model not found"))
	uassert.True(t, strings.Contains(Render("model/0"+itoa(id)), "Model not found"))
}

func itoa(i int) string { return JoinInts([]int{i}) }

// TestVerifyDetectsChangedBytes: Verify re-hashes the stored bytes, so a
// change to them (made here directly, inside the package) is reported.
func TestVerifyDetectsChangedBytes(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	w := raw(t, walletHex)
	id := ByHash(gm.Hash(w))
	if id == 0 {
		id = uploadAll(cur, "wallet-v2", w, 689)
	}
	uassert.True(t, Verify(id))
	k := key(id)
	orig := raws.Get(k).(string)
	raws.Set(k, orig[:20]+"x"+orig[21:])
	uassert.False(t, Verify(id))
	raws.Set(k, orig)
	uassert.True(t, Verify(id))
}

// TestModelCapCountsOpenUploads: finished models plus open uploads never
// exceed MaxModelsPerUploader.
func TestModelCapCountsOpenUploads(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("dave")))
	for i := 0; i < MaxModelsPerUploader-1; i++ {
		// distinct valid 8-1 models: the threshold differs
		b := "GM1" + string([]byte{1, 8, 0, 1, 2, 8, 0, 1, 0, 1}) + string([]byte{byte(i + 1), 0}) + strings.Repeat("\x00", 8)
		uploadAll(cur, "cap", b, len(b))
	}
	Begin(cross(cur), "last", 100, strings.Repeat("ef", 32))
	uassert.AbortsWithMessage(t, cur, "registry: too many models", func() { Begin(cross(cur), "over", 100, strings.Repeat("ee", 32)) })
}

// TestRenderHomeBounded: the home page lists at most renderLimit models,
// newest first.
func TestRenderHomeBounded(cur realm, t *testing.T) {
	for k := 0; models.Size() <= renderLimit; k++ {
		testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("bulk" + itoa(k))))
		for i := 0; i < 20 && models.Size() <= renderLimit; i++ {
			b := "GM1" + string([]byte{1, 8, 0, 1, 2, 8, 0, 1, 0, 1}) + string([]byte{byte(i + 100), byte(k + 1)}) + strings.Repeat("\x00", 8)
			uploadAll(cur, "bulk", b, len(b))
		}
	}
	home := Render("")
	uassert.Equal(t, renderLimit, strings.Count(home, "/registry:model/"))
	uassert.True(t, strings.Contains(home, "latest "+itoa(renderLimit)+" shown"))
	newest := 0
	models.ReverseIterateByOffset(0, 1, func(k string, v any) bool { newest, _ = strconv.Atoi(k); return true })
	uassert.True(t, strings.Contains(home, ":model/"+itoa(newest)+")"))
}

// TestBadIDs: IDs that were never issued (zero, negative, very large) report
// "unknown upload" / "unknown model".
func TestBadIDs(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice))
	for _, id := range []int{0, -1, -1000000000, 9999999999, 10000000000} {
		uassert.AbortsWithMessage(t, cur, "registry: unknown upload", func() { Cancel(cross(cur), id) })
		uassert.PanicsWithMessage(t, cur, "registry: unknown upload", func() { UploadStatus(id) })
		uassert.PanicsWithMessage(t, cur, "registry: unknown model", func() { Info(id) })
		uassert.False(t, Exists(id))
	}
}

// TestCancelFreesQuota: a cancelled upload no longer counts toward MaxOpenUploads.
func TestCancelFreesQuota(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(testutils.TestAddress("erin")))
	a := Begin(cross(cur), "q1", 100, strings.Repeat("a1", 32))
	Begin(cross(cur), "q2", 100, strings.Repeat("a2", 32))
	uassert.AbortsWithMessage(t, cur, "registry: too many open uploads", func() { Begin(cross(cur), "q3", 100, strings.Repeat("a3", 32)) })
	Cancel(cross(cur), a)
	Begin(cross(cur), "q3", 100, strings.Repeat("a3", 32)) // the freed slot is usable
}
