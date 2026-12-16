"""Small gnokey wrapper: MsgCall transactions and free queries, with a log.

Networks: local (gnodev), onyx (onyx-1 testnet), mainnet (gnoland-1).
Environment:
  XOREALM_NET      network name (default local)
  XOREALM_PASSFILE file holding the keyring passphrase (piped to gnokey on stdin,
                   never printed); default ../citadel-secrets/keyring-passphrase.txt
  GNOKEY           gnokey binary (default ~/.gno/bin-v1.8.1/gnokey; the chains need v1.7.1+)
Every call appends its command (long args shortened), output and parsed
result to the log file the caller passes.
"""
import base64
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
NETS = {
    "local": ("dev", "http://127.0.0.1:26657"),
    "onyx": ("onyx-1", "https://rpc.onyx.testnets.gno.land:443"),
    "mainnet": ("gnoland-1", "https://rpc.gno.land:443"),
}
GNOKEY = os.environ.get("GNOKEY", os.path.expanduser("~/.gno/bin-v1.8.1/gnokey"))
DEPLOYER = "g1sxp3p0hkwr6kx8tl59qfx4chk0gs0vgqr79m4j"


def net():
    return NETS[os.environ.get("XOREALM_NET", "local")]


def realm(name):
    """Package path of a XORealm realm (or 'gm'/'guard' for the p/ packages).

    'vault' is the vault on guard + hub at xorealm/apps/vault (15 Dec); the
    first vault stays live at xorealm/vault as 'vault-v1'."""
    kind = "p" if name in ("gm", "guard") else "r"
    sub = {"vault": "apps/vault", "vault-v1": "vault", "tictactoe": "apps/tictactoe",
           "digits": "apps/digits", "digits-v1": "digits", "lending": "apps/lending"}.get(name, name)
    if PREFIX:
        sub = PREFIX + "/" + sub
    return "gno.land/%s/%s/xorealm/%s" % (kind, DEPLOYER, sub)


# XOREALM_PREFIX=v2 puts every package under .../xorealm/v2/... (the v2 release).
PREFIX = os.environ.get("XOREALM_PREFIX", "").strip("/")


def rewrite_paths(text):
    """Point every XORealm import and module path at the PREFIX release."""
    if not PREFIX:
        return text
    return re.sub(r"(gno\.land/[pr]/%s/xorealm/)(?!%s/)" % (DEPLOYER, re.escape(PREFIX)),
                  r"\g<1>%s/" % PREFIX, text)


def address_of(key):
    """The g1 address of keyring key `key` (from `gnokey list`; no secrets read)."""
    out = subprocess.run([GNOKEY, "list"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = re.match(r"\d+\. (\S+) \((\w+)\) - addr: (g1[0-9a-z]{38})", line)
        if m and m.group(1) == key:
            return m.group(3)
    raise SystemExit("key %s not in the keyring" % key)


def _passphrase():
    path = os.environ.get("XOREALM_PASSFILE",
                          os.path.join(HERE, "..", "..", "citadel-secrets", "keyring-passphrase.txt"))
    return open(path).read().strip()


def _short(a):
    return a if len(a) <= 80 else "<%d chars>" % len(a)


def _parse(out):
    r = {"ok": out.strip().startswith("OK!") or "\nOK!" in out}
    for k, pat in (("gas_used", r"GAS USED:[ \t]+(\d+)"), ("gas_wanted", r"GAS WANTED:[ \t]+(\d+)"),
                   ("height", r"HEIGHT:[ \t]+(\d+)"), ("tx", r"TX HASH:[ \t]+(\S+)"),
                   ("storage_delta", r"STORAGE DELTA:[ \t]+(-?\d+)"), ("storage_fee", r"STORAGE FEE:[ \t]+(\d+)")):
        m = re.search(pat, out)
        if m:
            r[k] = int(m.group(1)) if k not in ("tx",) else m.group(1)
    vals = re.findall(r"^\((.*)\)\s*$", out, re.M)
    if vals:
        r["data"] = "\n".join(vals)  # one line per return value
    if not r["ok"]:
        m = re.search(r"^Data: (.*)$", out, re.M)
        logm = re.search(r"log:(.*?)(?: during operation|$)", out, re.M)
        r["error"] = " | ".join(x.group(1).strip()[:300] for x in (m, logm) if x) or out.strip()[-300:] or "no output"
    return r


def _run(cmd):
    """Run a signed gnokey command; retry up to 3 times when the node has not yet
    seen the previous transaction's sequence ("signature verification failed")."""
    for attempt in range(4):
        p = subprocess.run(cmd, input=_passphrase() + "\n", capture_output=True, text=True)
        out = p.stdout + p.stderr
        if "signature verification failed" not in out or attempt == 3:
            return out
        time.sleep(3)


def call(log, key, pkg, fn, args=(), gas=10_000_000, send="", max_deposit="100000000ugnot"):
    """Broadcast a MsgCall signed by keyring key `key`. Returns the parsed result dict."""
    chain_id, remote = net()
    fee = gas // 1000 + 1
    cmd = [GNOKEY, "maketx", "call", "-pkgpath", pkg, "-func", fn]
    for a in args:
        cmd += ["-args", str(a)]
    cmd += ["-gas-wanted", str(gas), "-gas-fee", "%dugnot" % fee, "-max-deposit", max_deposit,
            "-broadcast", "-chainid", chain_id, "-remote", remote, "-insecure-password-stdin"]
    if send:
        cmd += ["-send", send]
    cmd += [key]
    out = _run(cmd)
    r = _parse(out)
    r.update(fn=fn, pkg=pkg, key=key, args=[_short(str(a)) for a in args])
    log.write("### call %s.%s %s\n%s\n%s\n" % (pkg, fn, " ".join(r["args"]), out.strip(), json.dumps(r)))
    log.flush()
    return r


def send(log, key, to, amount_ugnot, gas=3_000_000):
    """Send ugnot from keyring key `key` to address `to`."""
    chain_id, remote = net()
    cmd = [GNOKEY, "maketx", "send", "-send", "%dugnot" % amount_ugnot, "-to", to,
           "-gas-wanted", str(gas), "-gas-fee", "%dugnot" % (gas // 1000 + 1),
           "-broadcast", "-chainid", chain_id, "-remote", remote, "-insecure-password-stdin", key]
    out = _run(cmd)
    r = _parse(out)
    r.update(fn="send", to=to, amount=amount_ugnot)
    log.write("### send %s %d\n%s\n%s\n" % (to, amount_ugnot, out.strip(), json.dumps(r)))
    log.flush()
    return r


def addpkg(log, key, pkgpath, pkgdir, gas=50_000_000, max_deposit="100000000ugnot"):
    chain_id, remote = net()
    cmd = [GNOKEY, "maketx", "addpkg", "-pkgpath", pkgpath, "-pkgdir", pkgdir,
           "-gas-wanted", str(gas), "-gas-fee", "%dugnot" % (gas // 1000 + 1), "-max-deposit", max_deposit,
           "-broadcast", "-chainid", chain_id, "-remote", remote, "-insecure-password-stdin", key]
    out = _run(cmd)
    r = _parse(out)
    r.update(fn="addpkg", pkg=pkgpath)
    log.write("### addpkg %s\n%s\n%s\n" % (pkgpath, out.strip(), json.dumps(r)))
    log.flush()
    return r


def query(path, data):
    """abci_query over JSON-RPC; returns (data string, error string)."""
    _, remote = net()
    url = remote.replace(":443", "") + "/abci_query?path=" + urllib.parse.quote('"%s"' % path) + \
        "&data=0x" + data.encode().hex()
    with urllib.request.urlopen(url, timeout=60) as f:
        res = json.load(f)["result"]["response"]["ResponseBase"]
    d = base64.b64decode(res["Data"]).decode() if res.get("Data") else ""
    return d, res.get("Error")


def qeval(expr):
    return query("vm/qeval", expr)


def qrender(pkg, path=""):
    return query("vm/qrender", "%s:%s" % (pkg, path))
