"""Digit encoder: a drawing -> the 98-byte input of the 784-256-10 digit net.

The web page (web/encode.js) implements the same steps with the same integer
arithmetic, and both are checked against shared vectors (tools/digit_vectors.json).

Steps, all integer arithmetic, mirroring how MNIST digits were prepared:
  1. ink bounding box: pixels with value >= INK (canvas values 0..255, ink high).
     No ink -> all-zero input.
  2. square crop: side = max(box width, box height), the box centred in it
     (pixels outside the canvas count as 0).
  3. resample the square to 20x20 with a box filter: cell (u, v) averages the
     source pixels in [x0 + u*side//20, x0 + (u+1)*side//20) (at least one pixel).
  4. place the 20x20 image in a 28x28 frame so its centre of mass lands on
     pixel (14, 14): shift = (14*S - Sx) // S rounded half up, using floor
     division; pixels shifted out of the frame are dropped.
  5. bit i = pixel_i > 127 (row-major, i = row*28 + col), packed LSB-first:
     bit i -> byte i//8, bit i%8. That is the encoding the net was trained on.

usage:
  python3 -I tools/encode_digit.py check <mnist t10k images.gz> <labels.gz> <model.gm1> [n]
      upscales MNIST test digits x10 (nearest), encodes them, reports accuracy
  python3 -I tools/encode_digit.py vectors <images.gz> <out.json> [n]
      writes shared encoder test vectors for web/encode.js
"""
import gzip
import json
import os
import struct
import sys

INK = 32
BOX = 20
FRAME = 28


def floordiv(a, b):
    """Floor division (Python's //), written out to match the JS port."""
    q = a // b
    return q


def encode(gray):
    """gray: list of H rows of W ints 0..255 (ink high). Returns 98 bytes."""
    h, w = len(gray), len(gray[0])
    xs = [x for y in range(h) for x in range(w) if gray[y][x] >= INK]
    if not xs:
        return bytes(98)
    ys = [y for y in range(h) for x in range(w) if gray[y][x] >= INK]
    x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    side = max(x1 - x0, y1 - y0)
    sx0 = x0 - floordiv(side - (x1 - x0), 2)
    sy0 = y0 - floordiv(side - (y1 - y0), 2)

    def px(x, y):
        return gray[y][x] if 0 <= x < w and 0 <= y < h else 0

    box = [[0] * BOX for _ in range(BOX)]
    for v in range(BOX):
        ya = sy0 + floordiv(v * side, BOX)
        yb = max(sy0 + floordiv((v + 1) * side, BOX), ya + 1)
        for u in range(BOX):
            xa = sx0 + floordiv(u * side, BOX)
            xb = max(sx0 + floordiv((u + 1) * side, BOX), xa + 1)
            s = 0
            for y in range(ya, yb):
                for x in range(xa, xb):
                    s += px(x, y)
            box[v][u] = floordiv(s, (yb - ya) * (xb - xa))
    # centre of mass of the 20x20 image placed at offset (4, 4)
    S = Sx = Sy = 0
    for v in range(BOX):
        for u in range(BOX):
            p = box[v][u]
            S += p
            Sx += (u + 4) * p
            Sy += (v + 4) * p
    dx = dy = 0
    if S > 0:
        dx = floordiv(2 * (14 * S - Sx) + S, 2 * S)  # round half up
        dy = floordiv(2 * (14 * S - Sy) + S, 2 * S)
    img = [[0] * FRAME for _ in range(FRAME)]
    for v in range(BOX):
        for u in range(BOX):
            r, c = v + 4 + dy, u + 4 + dx
            if 0 <= r < FRAME and 0 <= c < FRAME:
                img[r][c] = box[v][u]
    out = bytearray(98)
    for r in range(FRAME):
        for c in range(FRAME):
            if img[r][c] > 127:
                i = r * FRAME + c
                out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def load_images(path, n):
    raw = gzip.open(path).read()
    _, cnt, rows, cols = struct.unpack(">IIII", raw[:16])
    n = min(n, cnt)
    imgs = []
    for k in range(n):
        o = 16 + k * rows * cols
        imgs.append([list(raw[o + r * cols:o + (r + 1) * cols]) for r in range(rows)])
    return imgs


def load_labels(path, n):
    raw = gzip.open(path).read()
    return list(raw[8:8 + n])


def upscale(img, k):
    return [[img[r // k][c // k] for c in range(len(img[0]) * k)] for r in range(len(img) * k)]


def main(argv):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import gm1ref
    if argv[0] == "check":
        n = int(argv[4]) if len(argv) > 4 else 500
        imgs, labels = load_images(argv[1], n), load_labels(argv[2], n)
        model = open(argv[3], "rb").read()
        direct = ok = 0
        for img, y in zip(imgs, labels):
            bits = [1 if img[r][c] > 127 else 0 for r in range(28) for c in range(28)]
            direct += gm1ref.evaluate(model, gm1ref.pack_bits(bits))[1] == y
            ok += gm1ref.evaluate(model, encode(upscale(img, 10)))[1] == y
        print("n=%d direct MNIST encoding: %.1f%%  canvas encoder (x10 upscale): %.1f%%"
              % (n, 100.0 * direct / n, 100.0 * ok / n))
    elif argv[0] == "vectors":
        n = int(argv[3]) if len(argv) > 3 else 12
        imgs = load_images(argv[1], n)
        vec = []
        for k, img in enumerate(imgs):
            big = upscale(img, 4) if k % 2 == 0 else upscale(img, 5)
            if k % 3 == 2:  # off-centre in a wider canvas
                big = [[0] * 37 + row + [0] * 11 for row in big] + [[0] * (len(big[0]) + 48) for _ in range(9)]
            # store the canvas as runs: [y, x, length, value] for non-zero pixels
            runs = []
            for y, row in enumerate(big):
                x = 0
                while x < len(row):
                    n = 1
                    while x + n < len(row) and row[x + n] == row[x]:
                        n += 1
                    if row[x]:
                        runs.append([y, x, n, row[x]])
                    x += n
            vec.append({"w": len(big[0]), "h": len(big), "runs": runs, "hex": encode(big).hex()})
        # synthetic lopsided shapes: ink mass far from the box centre, so the
        # centre-of-mass shift is negative and fractional (floor vs trunc differ)
        shapes = []
        for k in range(6):
            g = [[0] * 120 for _ in range(120)]
            for y in range(10, 110):
                for x in range(10, 10 + 6 + 3 * k):  # heavy left bar
                    g[y][x] = 255
            for x in range(10, 110):
                for y in range(10, 14 + k):  # thin top bar
                    g[y][x] = 200
            shapes.append(g)
            shapes.append([row[::-1] for row in g[::-1]])  # mirrored: heavy right/bottom
        g = [row[:] for row in shapes[0]]
        g[115][115] = INK  # a faint pixel of exactly INK extends the box
        shapes.append(g)
        for big in shapes:
            runs = []
            for y, row in enumerate(big):
                x = 0
                while x < len(row):
                    n = 1
                    while x + n < len(row) and row[x + n] == row[x]:
                        n += 1
                    if row[x]:
                        runs.append([y, x, n, row[x]])
                    x += n
            vec.append({"w": len(big[0]), "h": len(big), "runs": runs, "hex": encode(big).hex()})
        vec.append({"w": 280, "h": 280, "runs": [], "hex": bytes(98).hex()})
        json.dump({"vectors": vec}, open(argv[2], "w"), separators=(",", ":"))
        print("wrote", len(vec), "vectors")


if __name__ == "__main__":
    main(sys.argv[1:])
