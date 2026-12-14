"""Wording check: banned names and claims must not appear in the repo.

Whole-word, case-insensitive, over every tracked text file (and any extra
paths given). Exit 1 and list each hit when one is found.

usage: python3 -I tools/check_words.py [extra paths...]
"""
import os
import re
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

# Other projects' names: Citadel uses its own terms ("bit layer", "model", "engine").
NAMES = ["TapeOut", "tape-out", "circuit", "circuits", "chip", "netlist", "onchAIn", "ByteChat",
         "Outguard", "Hobwit", "Realm Tap", "Phala", "Nandloom", "Sequoia", "Latent", "X Layer",
         "BNB", "Hedera"]
# Claims Citadel does not make.
CLAIMS = ["AI stops attackers", "5.4% loss", "private inference", "trustless",
          "detects drainers", "TODO", "FIXME", "XXX", "hacky", "unfortunately", "just a toy"]
# Banned in prose only (README, docs, web page text): code comments use
# "first" in its ordinary sense ("the first index holding the highest score").
PROSE_ONLY = ["first"]
PROSE = (".md", ".html", ".txt")
SKIP = {"tools/check_words.py"}


def files(extra):
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout.split()
    return [os.path.join(ROOT, f) for f in out if f not in SKIP] + list(extra)


def main(extra):
    def rx(w):
        return re.compile(r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", re.I)
    pats = [(w, rx(w)) for w in NAMES + CLAIMS]
    prose = [(w, rx(w)) for w in PROSE_ONLY]
    hits = 0
    for path in files(extra):
        if path.endswith((".gm1", ".png", ".jpg")) or "_data_test.gno" in path or "z_diff_gen" in path:
            continue
        try:
            text = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        active = pats + (prose if path.endswith(PROSE) else [])
        for n, line in enumerate(text.splitlines(), 1):
            for w, p in active:
                if p.search(line):
                    hits += 1
                    print("%s:%d: %r" % (os.path.relpath(path, ROOT), n, w))
    print("word check: %d hit(s)" % hits)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
