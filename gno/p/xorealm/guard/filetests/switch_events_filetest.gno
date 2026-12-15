// PKGPATH: gno.land/r/demo/switchevents
package switchevents

import (
	"strings"

	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
)

// The switch emits one event per state change: proposed, cancelled,
// proposed again, and switched at the activation height.
func main(cur realm) {
	a := guard.ModelRef{ID: 1, SHA: strings.Repeat("a", 64)}
	b := guard.ModelRef{ID: 2, SHA: strings.Repeat("b", 64)}
	s := guard.NewSwitch(a, 10, cur)
	s.Propose(b, 100)
	s.Cancel(105)
	s.Propose(b, 106)
	println(s.Apply(115), s.Apply(116))
}

// Output:
// false true

// Events:
// [
//   {
//     "type": "ModelSwitchProposed",
//     "attrs": [
//       {
//         "key": "realm",
//         "value": "gno.land/r/demo/switchevents"
//       },
//       {
//         "key": "id",
//         "value": "2"
//       },
//       {
//         "key": "sha256",
//         "value": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
//       },
//       {
//         "key": "activate_at",
//         "value": "110"
//       }
//     ],
//     "pkg_path": "gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
//   },
//   {
//     "type": "ModelSwitchCancelled",
//     "attrs": [
//       {
//         "key": "realm",
//         "value": "gno.land/r/demo/switchevents"
//       },
//       {
//         "key": "id",
//         "value": "2"
//       },
//       {
//         "key": "sha256",
//         "value": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
//       }
//     ],
//     "pkg_path": "gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
//   },
//   {
//     "type": "ModelSwitchProposed",
//     "attrs": [
//       {
//         "key": "realm",
//         "value": "gno.land/r/demo/switchevents"
//       },
//       {
//         "key": "id",
//         "value": "2"
//       },
//       {
//         "key": "sha256",
//         "value": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
//       },
//       {
//         "key": "activate_at",
//         "value": "116"
//       }
//     ],
//     "pkg_path": "gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
//   },
//   {
//     "type": "ModelSwitched",
//     "attrs": [
//       {
//         "key": "realm",
//         "value": "gno.land/r/demo/switchevents"
//       },
//       {
//         "key": "id",
//         "value": "2"
//       },
//       {
//         "key": "sha256",
//         "value": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
//       },
//       {
//         "key": "height",
//         "value": "116"
//       }
//     ],
//     "pkg_path": "gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
//   }
// ]
