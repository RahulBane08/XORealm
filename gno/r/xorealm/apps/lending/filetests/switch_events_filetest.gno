// PKGPATH: gno.land/r/demo/lendingevents
package lendingevents

import (
	"strings"
	"testing"

	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/gm"
	"gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
	"gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
)

// tiny is a 64-input, 3-class model that always answers class 2.
func tiny() string {
	le16 := func(v int) string { return string([]byte{byte(v), byte(v >> 8)}) }
	s := "GM1" + string([]byte{1}) + le16(64) + string([]byte{1}) + string([]byte{2}) + le16(64) + le16(3) + string([]byte{1})
	for j := 0; j < 3; j++ {
		thr := 40
		if j == 2 {
			thr = 0
		}
		s += le16(thr) + strings.Repeat("\x00", 8)
	}
	return s
}

// The lending realm (not the guard package) emits the switch events, so
// they carry the lending realm's pkg_path.
func main(cur realm) {
	b := tiny()
	up := hub.Begin(cross(cur), "always-block", len(b), gm.Hash(b))
	hub.Append(cross(cur), up, []byte(b))
	id := hub.Finish(cross(cur), up)

	testing.SetRealm(testing.NewUserRealm(lending.Council))
	lending.ProposeModel(cross(cur), id)
	lending.CancelModel(cross(cur))
	lending.ProposeModel(cross(cur), id)
	testing.SkipHeights(lending.SwitchDelay)
	lending.ProposeModel(cross(cur), 0) // applies the due switch, then proposes removal
	println(lending.Render("") != "")
}

// Output:
// true

// Events:
// [
//   {
//     "type": "UploadBegin",
//     "attrs": [
//       {
//         "key": "upload",
//         "value": "1"
//       },
//       {
//         "key": "name",
//         "value": "always-block"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       },
//       {
//         "key": "bytes",
//         "value": "43"
//       },
//       {
//         "key": "uploader",
//         "value": "g1e5vmhj0kk4t8fpdw0xmmjgm0plj37sfflqw9xf"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
//   },
//   {
//     "type": "ModelRegistered",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "1"
//       },
//       {
//         "key": "name",
//         "value": "always-block"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       },
//       {
//         "key": "shape",
//         "value": "64-3"
//       },
//       {
//         "key": "uploader",
//         "value": "g1e5vmhj0kk4t8fpdw0xmmjgm0plj37sfflqw9xf"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/hub"
//   },
//   {
//     "type": "ModelSwitchProposed",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "1"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       },
//       {
//         "key": "activate_at",
//         "value": "223"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
//   },
//   {
//     "type": "ModelSwitchCancelled",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "1"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
//   },
//   {
//     "type": "ModelSwitchProposed",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "1"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       },
//       {
//         "key": "activate_at",
//         "value": "223"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
//   },
//   {
//     "type": "ModelSwitched",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "1"
//       },
//       {
//         "key": "sha256",
//         "value": "fa3336aacc0e5b036fbbbb50af3070ad7648000c21d081723c70d08013c6be9b"
//       },
//       {
//         "key": "height",
//         "value": "223"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
//   },
//   {
//     "type": "ModelSwitchProposed",
//     "attrs": [
//       {
//         "key": "id",
//         "value": "0"
//       },
//       {
//         "key": "sha256",
//         "value": ""
//       },
//       {
//         "key": "activate_at",
//         "value": "323"
//       }
//     ],
//     "pkg_path": "gno.land/r/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/apps/lending"
//   }
// ]
