"""Mutation test runner: every mutant must turn the package's suite RED.

A mutant spec (tools/mutants/<name>.py) defines PKG (package dir, relative to
the repo root) and MUTANTS. The runner copies the package to a scratch directory, applies one source mutation at a
time, runs `gno test` there, and reports RED (some test failed) or GREEN
(the mutant survived). The unmutated copy must be GREEN first. The random
differential test for gm (z_diff_gen_test.gno, from tools/gen_diff.py) must
already be present in that package directory.

usage: python3 -I tools/mutate.py <spec: gm|registry|...> <scratch_dir>
env:   GNO (default ~/.gno/bin-v1.8.1/gno), GNOROOT
exit:  0 when every mutant is RED and the baseline is GREEN, else 1
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GNO = os.environ.get("GNO", os.path.expanduser("~/.gno/bin-v1.8.1/gno"))

# (name, file, old, new, occurrence index or None for "must be unique")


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


def main(spec, scratch):
    ns = {}
    exec(open(os.path.join(HERE, "mutants", spec + ".py")).read(), ns)
    MUTANTS = ns["MUTANTS"]
    pkg = os.path.join(HERE, "..", ns["PKG"])
    work = os.path.join(scratch, spec + "-mut", os.path.basename(pkg))
    shutil.rmtree(os.path.dirname(work), ignore_errors=True)
    # keep the package inside a gnowork.toml workspace so local imports resolve
    shutil.copytree(os.path.join(HERE, "..", "gno"), os.path.join(os.path.dirname(work), "gno"),
                    ignore=shutil.ignore_patterns("z_diff_gen_test.gno") if spec != "gm" else None)
    work = os.path.join(os.path.dirname(work), "gno", os.path.relpath(pkg, os.path.join(HERE, "..", "gno")))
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
    print("mutants: %d, red: %d, survived or invalid: %d" % (len(MUTANTS), len(MUTANTS) - survivors, survivors))
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
