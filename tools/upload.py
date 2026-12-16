"""Upload a GM1 model to the XORealm Model Hub (or the registry) in chunks; resumes if interrupted.

usage: XOREALM_NET=local|onyx|mainnet python3 -I tools/upload.py <model.gm1> <name> [key] [chunk_bytes]

Steps: if the registry already holds a model with this SHA-256 uploaded by
this key, print its ID and stop (registered by another address: refuse). Otherwise reuse the upload ID saved in build/uploads/<net>-<sha>.json
(when the registry still has that upload) or call Begin; Append the bytes the
registry has not received yet (UploadStatus says how many); then Finish.
Every transaction is logged to build/logs/upload-<net>-<name>.log.
XOREALM_STORE=hub|registry picks the target realm (default hub).
UPLOAD_MAX_APPENDS=n stops after n Append transactions (to rehearse a resume).
"""
import base64
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain  # noqa: E402
import gm1ref  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def ints(s):
    return [int(x) for x in re.findall(r"-?\d+", s)]


def main(path, name, key="citadel-deployer", chunk=16384):
    b = open(path, "rb").read()
    gm1ref.parse(b)  # refuse to upload a model the registry would reject
    sha = gm1ref.sha256_hex(b)
    net = os.environ.get("XOREALM_NET", "local")
    store = os.environ.get("XOREALM_STORE", "hub")
    reg = chain.realm(store)
    os.makedirs(os.path.join(ROOT, "build", "logs"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "build", "uploads"), exist_ok=True)
    log = open(os.path.join(ROOT, "build", "logs", "upload-%s-%s.log" % (net, name)), "a")
    state = os.path.join(ROOT, "build", "uploads", "%s-%s-%s.json" % (net, store, sha))

    d, err = chain.qeval('%s.ByHash("%s")' % (reg, sha))
    if err:
        sys.exit("qeval ByHash failed: %s" % err)
    if ints(d) and ints(d)[0] > 0:
        mid = ints(d)[0]
        # model files are public, so anyone can register the same bytes; reuse
        # the entry only when this key uploaded it (its owner sets fees and listing)
        info, err = chain.qeval("%s.Info(%d)" % (reg, mid))
        if err:
            sys.exit("qeval Info failed: %s" % err)
        # Info returns (name, sha256, bytes, shape, uploader, height): the uploader
        # is the 4th string value; the name could itself look like an address
        strs = re.findall(r'\("([^"]*)" string\)', info)
        owner = [strs[3]] if len(strs) == 4 else []
        want = chain.address_of(key)
        if owner != [want]:
            sys.exit("model %d (sha256 %s) is registered by %s, not by %s (%s); refusing to reuse it"
                     % (mid, sha, owner[0] if owner else "?", key, want))
        print("already registered by %s: model id %d sha256 %s" % (key, mid, sha))
        return mid

    up, got = None, 0
    if os.path.exists(state):
        up = json.load(open(state))["upload"]
        d, err = chain.qeval("%s.UploadStatus(%d)" % (reg, up))
        if err:
            up = None
        else:
            got = ints(d)[0]
    if up is None:
        r = chain.call(log, key, reg, "Begin", [name, len(b), sha], gas=30_000_000)
        if not r["ok"]:
            sys.exit("Begin failed: %s" % r.get("error"))
        up = ints(r["data"])[0]
        json.dump({"upload": up, "name": name, "sha256": sha}, open(state, "w"))
        print("Begin: upload %d (gas %s, tx %s)" % (up, r.get("gas_used"), r.get("tx")))

    budget = int(os.environ.get("UPLOAD_MAX_APPENDS", "0")) or None
    while got < len(b):
        if budget is not None:
            if budget == 0:
                sys.exit("stopped after UPLOAD_MAX_APPENDS appends at byte %d (rerun to resume)" % got)
            budget -= 1
        part = b[got:got + chunk]
        gas = 30_000_000 + 2_000 * len(part)
        r = chain.call(log, key, reg, "Append", [up, base64.b64encode(part).decode()], gas=gas)
        if not r["ok"]:
            sys.exit("Append failed at byte %d: %s (rerun to resume)" % (got, r.get("error")))
        got = ints(r["data"])[0]
        print("Append: %d/%d bytes (gas %s, tx %s)" % (got, len(b), r.get("gas_used"), r.get("tx")))

    # Finish stores the parsed model: a 243 KB net needs a 121.6 GNOT deposit
    # (1,215,601 bytes at 100 ugnot/B on Onyx, 15 Dec), over the default 100 GNOT cap.
    # The cap is a ceiling; only the storage actually used is charged.
    r = chain.call(log, key, reg, "Finish", [up], gas=2_500_000_000,
                   max_deposit=os.environ.get("UPLOAD_MAX_DEPOSIT", "300000000ugnot"))
    if not r["ok"]:
        sys.exit("Finish failed: %s" % r.get("error"))
    mid = ints(r["data"])[0]
    print("Finish: model id %d (gas %s, storage delta %s, tx %s)" % (mid, r.get("gas_used"), r.get("storage_delta"), r.get("tx")))
    os.remove(state)
    return mid


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], *(a[2:3] or []), *([int(a[3])] if len(a) > 3 else []))
