"""Mutants for gno/p/xorealm/gm: (name, file, old, new, occurrence or None)."""

PKG = "gno/p/xorealm/gm"

MUTANTS = [
    ("count64 drops top plane", "count64.gno", "\treturn ", None, None),
    ("no upper threshold clamp", "gm.gno", "if t > ln+1 {", "if false && t > ln+1 {", None),
    ("no lower threshold clamp", "gm.gno", "if t < 0 {", "if false && t < 0 {", None),
    ("tie picks last (single path)", "gm.gno", "if j == 0 || sc > bs {", "if j == 0 || sc >= bs {", 0),
    ("tie picks last (wide path)", "gm.gno", "if j == 0 || sc > bs {", "if j == 0 || sc >= bs {", 1),
    ("carry ripple stops early", "gm.gno", "for b := 7; cy != 0 && b < nb; b++ {", "for b := 7; cy != 0 && b < nb-1; b++ {", None),
    ("below7 skips plane 3", "gm.gno", "\tlt |= eq & ^c3 & u[3]\n", "\n", None),
    ("pad bits kept in weights", "gm.gno", "\t\t\t\t\tv &= mask\n", "\t\t\t\t\tv &= ^uint64(0) | mask\n", None),
    ("input mask dropped (single)", "gm.gno", "\tx &= m.inMask\n", "\n", None),
    ("input mask dropped (wide)", "gm.gno", "\tx[m.inWords-1] &= m.inMask\n", "\n", None),
    ("int16 sign off by one", "gm.gno", "t -= 65536", "t -= 65535", None),
    ("tail byte shift", "gm.gno", "x[full] = x[full]<<8 | uint64(s[i])", "x[full] = x[full]<<7 | uint64(s[i])", None),
    ("score offset", "gm.gno", "d = append(d, uint64(int64(ln-thr[j])))", "d = append(d, uint64(int64(ln-thr[j]+1)))", None),
    ("neuron compare <=", "gm.gno", "\t\tif e < d[ut+j] {", "\t\tif e <= d[ut+j] {", None),
    ("sliced compare skips plane 0", "gm.gno", "for b := nb - 1; b >= 0; b-- {", "for b := nb - 1; b >= 1; b-- {", None),
    ("no width-chain check", "gm.gno", "if ln != prev {", "if false && ln != prev {", None),
    ("no zero-size check", "gm.gno", "if ln == 0 || lo == 0 || ln > MaxWidth", "if ln > MaxWidth", None),
    ("no mode-1-last check", "gm.gno", "if mode == 1 && li != nl-1 {", "if false && mode == 1 && li != nl-1 {", None),
    ("no trailing check", "gm.gno", "if p != len(b) {", "if false && p != len(b) {", None),
    ("transpose64 mask shift", "gm.gno", "m ^= m << uint(j>>1)", "m ^= m << uint(j)", None),
    ("partial group reads past lo", "gm.gno", "if j := g*64 + r; j < lo {", "if j := g*64 + r; j <= lo {", None),
    ("no size cap", "gm.gno", "if len(b) > MaxBytes {", "if false && len(b) > MaxBytes {", None),
]

