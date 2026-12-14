"""Tests for tools/gm1ref.py: goldens match exactly and malformed models raise
the same messages the Gno package panics with.

usage: python3 -m unittest discover -s tools -p "test_*.py"   (from the repo root)
"""
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gm1ref  # noqa: E402


def golden(model, gold):
    m = open(os.path.join(ROOT, model), "rb").read()
    vec = json.load(open(os.path.join(ROOT, gold)))["vectors"]
    n = 0
    for v in vec:
        inp = bytes.fromhex(v.get("in", v.get("input_hex")))
        assert gm1ref.evaluate(m, inp) == (v["scores"], v["argmax"]), n
        n += 1
    return n


class Golden(unittest.TestCase):
    def test_wallet(self):
        self.assertEqual(golden("models/wallet/wallet-v2-pre.gm1", "models/wallet/golden-pre.json"), 1300)

    def test_digits(self):
        self.assertEqual(golden("models/digits/digits-784-256-10.gm1", "models/digits/golden.json"), 256)
        m = open(os.path.join(ROOT, "models/digits/digits-784-256-10.gm1"), "rb").read()
        self.assertEqual(gm1ref.sha256_hex(m), "f4e70d0022fcb807bd7f4cfe4a0773cd9a63cce21757e83404822fa384208281")


class Rejects(unittest.TestCase):
    def check(self, b, msg):
        with self.assertRaises(gm1ref.GM1Error) as cm:
            gm1ref.parse(b)
        self.assertEqual(str(cm.exception), msg)

    def test_rules(self):
        good = gm1ref.encode(8, [(8, 0, [(4, 0)] * 4), (4, 1, [(1, 0)] * 3)])
        gm1ref.parse(good)
        self.check(b"", "gm: bad header")
        self.check(gm1ref.encode(200, [(64, 1, [(0, 0)] * 2)]), "gm: layer width mismatch")
        self.check(gm1ref.encode(8, [(8, 0, [(0, 0)] * 64), (60, 1, [(0, 0)] * 2)]), "gm: layer width mismatch")
        self.check(gm1ref.encode(8, [(8, 1, [(0, 0)] * 4), (4, 1, [(0, 0)] * 3)]), "gm: mode 1 must be last")
        self.check(gm1ref.encode(8, [(8, 0, [(0, 0)] * 4), (4, 0, [(0, 0)] * 3)]), "gm: last layer must be mode 1")
        self.check(gm1ref.encode(8, [(8, 1, [])]), "gm: bad layer size")
        self.check(good[:-1], "gm: truncated layer")
        self.check(good + b"x", "gm: trailing bytes")


if __name__ == "__main__":
    unittest.main()
