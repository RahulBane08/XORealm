"""Measure p/xorealm/gm eval gas with gno test and assert the budgets.

eval gas = (GAS of TestGas<X>Eval<N> - GAS of TestGas<X>Base) / N, where the
base test does the same parse and input decode without calling Eval.

usage: python3 -I tools/gas_gm.py      (from the repo root)
exit:  0 when every budget holds, 1 otherwise
"""
import os
import re
import subprocess
import sys

PKG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gno", "p", "xorealm", "gm")
GNO = os.environ.get("GNO", os.path.expanduser("~/.gno/bin-v1.8.1/gno"))
BUDGETS = [("Wallet", 100, 350_000, "64-64-3"), ("Digits", 10, 15_000_000, "784-256-10")]

out = subprocess.run([GNO, "test", "-v", "-run", "TestGas", "."], cwd=PKG,
                     capture_output=True, text=True)
out = out.stdout + out.stderr
gas, cur = {}, None
for line in out.splitlines():
    m = re.match(r"--- PASS: (\S+)", line)
    if m:
        cur = m.group(1)
    m = re.match(r"--- GAS:\s+(\d+)", line)
    if m and cur:
        gas[cur] = int(m.group(1))
        cur = None  # one GAS line per test; later GAS lines belong to skipped tests
ok = True
for name, n, budget, shape in BUDGETS:
    base, run = gas.get("TestGas%sBase" % name), gas.get("TestGas%sEval%d" % (name, n))
    if base is None or run is None:
        print("%s: missing test output" % name)
        ok = False
        continue
    per = (run - base) // n
    verdict = "OK" if per <= budget else "OVER BUDGET"
    ok &= per <= budget
    print("%-7s %-11s eval-only gas %11s  (budget %s)  %s" % (name, shape, "{:,}".format(per), "{:,}".format(budget), verdict))
sys.exit(0 if ok else 1)
