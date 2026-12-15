// PKGPATH: gno.land/r/demo/switchspoof
package switchspoof

import (
	"strings"

	"gno.land/p/g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j/xorealm/guard"
)

// A realm value that is not the caller's own current cur is refused.
func main(cur realm) {
	saved := cur
	func(cur realm) {
		guard.NewSwitch(guard.ModelRef{ID: 1, SHA: strings.Repeat("a", 64)}, 1, saved)
	}(cross(cur))
}

// Error:
// switch: spoofed realm
