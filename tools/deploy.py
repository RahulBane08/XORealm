"""Deploy the XORealm packages in dependency order and wait until each is live.

usage: XOREALM_NET=local|onyx|mainnet [XOREALM_PREFIX=v2] python3 -I tools/deploy.py [--dry-run] [--only gm,guard]

For each package (gm, guard, registry, hub, digits-v1, apps/vault, apps/tictactoe, apps/digits):
  1. stage a copy holding only gnomod.toml and the non-test .gno files
     (test data stays off-chain; source is charged per byte at deploy);
  2. skip it when vm/qpkgmeta_json already reports it (live or inert);
  3. addpkg with the deployer key;
  4. poll vm/qpkgmeta_json until the status is "live". On networks with the
     inert policy an approver enables the package; the script prints the
     status and keeps polling (up to 30 minutes).
Logs: build/logs/deploy-<net>.log; summary in build/deploy-<net>.json.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ORDER = [("gm", "gno/p/xorealm/gm"), ("guard", "gno/p/xorealm/guard"),
         ("registry", "gno/r/xorealm/registry"), ("hub", "gno/r/xorealm/hub"),
         ("digits-v1", "gno/r/xorealm/digits"), ("vault", "gno/r/xorealm/apps/vault"),
         ("tictactoe", "gno/r/xorealm/apps/tictactoe"),
         ("digits", "gno/r/xorealm/apps/digits")]
# the v2 release (XOREALM_PREFIX=v2): library, hub and apps; registry and digits-v1 stay v1 only
ORDER_V2 = [("gm", "gno/p/xorealm/gm"), ("guard", "gno/p/xorealm/guard"), ("hub", "gno/r/xorealm/hub"),
            ("vault", "gno/r/xorealm/apps/vault"), ("tictactoe", "gno/r/xorealm/apps/tictactoe"),
            ("digits", "gno/r/xorealm/apps/digits"), ("lending", "gno/r/xorealm/apps/lending")]


def stage(src, dst):
    os.makedirs(dst)
    n = 0
    for f in sorted(os.listdir(src)):
        if f == "gnomod.toml" or (f.endswith(".gno") and not f.endswith("_test.gno") and not f.endswith("_filetest.gno")):
            text = chain.rewrite_paths(open(os.path.join(src, f)).read())
            check_names(os.path.join(src, f), text)
            open(os.path.join(dst, f), "w").write(text)
            n += len(text.encode())
    return n


# Names the chain's type check refuses at enable but local gno v1.8.1 accepts
# (measured on Onyx, 15 Dec): builtins as parameter/variable names, and
# `cur` used for anything but the realm parameter.
BUILTINS = "append|cap|clear|close|complex|copy|delete|imag|len|make|max|min|new|panic|print|println|real|recover"
BAD_NAMES = [
    re.compile(r"func [^{]*\(([^)]*,\s*)?(%s)\s+[\w\[\]*.]+" % BUILTINS),
    re.compile(r"\b(%s)\s*(,\s*\w+\s*)*:=" % BUILTINS),
    re.compile(r"\bcur\s*(,\s*\w+\s*)*:="),
    re.compile(r"func [^{]*\(([^)]*,\s*)?cur\s+(?!realm\b)[\w\[\]*.]+"),
]


def check_names(path, text):
    for i, line in enumerate(text.split("\n"), 1):
        code = line.split("//")[0]
        for rx in BAD_NAMES:
            if rx.search(code):
                raise SystemExit("deploy: %s:%d uses a name the chain refuses at enable: %s" % (path, i, line.strip()))


def status(pkg):
    d, err = chain.query("vm/qpkgmeta_json", pkg)
    if err:
        return "absent"
    try:
        return json.loads(d).get("status", "unknown")
    except ValueError:
        return d.strip() or "unknown"


def main(dry, only=None):
    net = os.environ.get("XOREALM_NET", "local")
    os.makedirs(os.path.join(ROOT, "build", "logs"), exist_ok=True)
    log = open(os.path.join(ROOT, "build", "logs", "deploy-%s.log" % net), "a")
    out = []
    tmp = tempfile.mkdtemp(prefix="xorealm-deploy-")
    try:
        for name, rel in (ORDER_V2 if chain.PREFIX else ORDER):
            if only and name not in only:
                continue
            pkg = chain.realm(name)
            st = status(pkg)
            d = os.path.join(tmp, name)
            size = stage(os.path.join(ROOT, rel), d)
            print("%-9s %-75s source %6d B  status %s" % (name, pkg, size, st))
            rec = {"name": name, "pkg": pkg, "source_bytes": size, "status_before": st}
            if st in ("live", "inert") or dry:
                out.append(rec)
                continue
            r = chain.addpkg(log, "citadel-deployer", pkg, d, gas=200_000_000)
            rec.update({k: r.get(k) for k in ("ok", "tx", "height", "gas_used", "storage_delta", "storage_fee", "error")})
            if not r["ok"]:
                out.append(rec)
                print("  addpkg failed:", r.get("error"))
                break
            print("  addpkg ok: gas %s, storage delta %s B, storage fee %s ugnot, tx %s" % (
                r.get("gas_used"), r.get("storage_delta"), r.get("storage_fee"), r.get("tx")))
            t0 = time.time()
            while True:
                st = status(pkg)
                if st == "live" or time.time() - t0 > 1800:
                    break
                print("  waiting for activation: status %s (%ds)" % (st, time.time() - t0))
                time.sleep(15)
            rec["status_after"] = st
            rec["seconds_to_live"] = round(time.time() - t0)
            out.append(rec)
            print("  status %s after %ds" % (st, rec["seconds_to_live"]))
            if st != "live":
                break
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tag = net + ("-" + chain.PREFIX if chain.PREFIX else "")
    json.dump(out, open(os.path.join(ROOT, "build", "deploy-%s.json" % tag), "w"), indent=1)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    main("--dry-run" in sys.argv, only)
