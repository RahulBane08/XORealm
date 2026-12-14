"""Mutation test for p/citadel/gm: every mutant must turn the suite RED.

Copies the package to a scratch directory, applies one source mutation at a
time, runs `gno test` there, and reports RED (some test failed) or GREEN
(the mutant survived). The unmutated copy must be GREEN first. The random
differential test (z_diff_gen_test.gno, from tools/gen_diff.py) must already
be present in the package directory.

usage: python3 -I tools/mutate_gm.py <scratch_dir>
env:   GNO (default ~/.gno/bin/gno), GNOROOT
exit:  0 when every mutant is RED and the baseline is GREEN, else 1
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "..", "gno", "p", "citadel", "gm")
GNO = os.environ.get("GNO", os.path.expanduser("~/.gno/bin/gno"))

# (name, file, old, new, occurrence index or None for "must be unique")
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
    ("no size cap", "gm.gno", "if len(b) > MaxBytes {", "if false && len(b) > MaxBytes {", None),
]


def apply(src, old, new, occ):
    if old == "\treturn " and new is None:
        # replace the last value of count64's return with 0
        i = src.rindex("\treturn ")
        j = src.index("\n", i)
        vals = src[i + 8:j].split(", ")
        top = vals[-1]  # keep the variable used so the mutant compiles
        return src[:i + 8] + ", ".join(vals[:-1] + ["%s ^ %s" % (top, top)]) + src[j:]
    n = src.count(old)
    if occ is None:
        assert n == 1, "mutation site not unique: %r (%d)" % (old, n)
        return src.replace(old, new)
    assert n > occ, "occurrence %d of %r missing" % (occ, old)
    k = -1
    for _ in range(occ + 1):
        k = src.index(old, k + 1)
    return src[:k] + new + src[k + len(old):]


def run(d):
    r = subprocess.run([GNO, "test", "."], cwd=d, capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)


def main(scratch):
    work = os.path.join(scratch, "gm-mut")
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(PKG, work)
    ok, _ = run(work)
    print("baseline:", "GREEN" if ok else "RED")
    if not ok:
        return 1
    survivors = 0
    for name, fn, old, new, occ in MUTANTS:
        path = os.path.join(work, fn)
        orig = open(path).read()
        open(path, "w").write(apply(orig, old, new, occ))
        green, out = run(work)
        open(path, "w").write(orig)
        fails = [l.split()[2] for l in out.splitlines() if l.startswith("--- FAIL")]
        invalid = "TypeCheckError" in out or "declared and not used" in out
        status = "INVALID (does not compile)" if invalid else "GREEN (SURVIVED)" if green else "RED"
        survivors += green or invalid
        print("%-32s %s  %s" % (name, status, ",".join(fails[:4]) or out.strip().splitlines()[-1][:80] if not green else ""))
    shutil.rmtree(work, ignore_errors=True)
    print("mutants: %d, red: %d, survived or invalid: %d" % (len(MUTANTS), len(MUTANTS) - survivors, survivors))
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
