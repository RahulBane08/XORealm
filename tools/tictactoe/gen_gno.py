"""Write gno/r/xorealm/apps/tictactoe/z_ttt_data_test.gno from models/tictactoe/
(ttt.gm1 + golden.json): the model hex and every O-to-move position with the
Python scores and the move the realm must play.

usage: python3 -I tools/tictactoe/gen_gno.py"""
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
model = open(os.path.join(ROOT, "models", "tictactoe", "ttt.gm1"), "rb").read()
g = json.load(open(os.path.join(ROOT, "models", "tictactoe", "golden.json")))
rows = ["%s:%d:%s" % (v["in"], v["move"], ",".join(map(str, v["scores"]))) for v in g["vectors"]]
out = os.path.join(ROOT, "gno", "r", "xorealm", "apps", "tictactoe", "z_ttt_data_test.gno")
with open(out, "w") as f:
    f.write("package tictactoe\n\n// Code generated from models/tictactoe/ (ttt.gm1, golden.json) by tools/tictactoe/gen_gno.py. DO NOT EDIT.\n\n")
    f.write('const tttHex = "%s"\n\n' % model.hex())
    f.write("// tttGolden: one row per O-to-move position, input hex:move:scores.\n")
    f.write("const tttGolden = `" + "\n".join(rows) + "`\n")
print(out, len(rows), "positions,", len(model), "bytes, sha", g["sha256"])
