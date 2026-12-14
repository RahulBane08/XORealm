// Digit encoder: a drawing -> the 98-byte (196 hex) input of the 784-256-10
// digit net. A line-for-line port of tools/encode_digit.py, in integer
// arithmetic, checked against tools/digit_vectors.json (web/test-encode.mjs).

export const INK = 32;
const BOX = 20;
const FRAME = 28;

// floor division for integers of either sign (Python's //)
function fdiv(a, b) {
  return Math.floor(a / b);
}

// gray: array of h rows, each an array of w ints 0..255 (ink high).
// Returns the input as a 196-character lowercase hex string.
export function encode(gray) {
  const h = gray.length, w = gray[0].length;
  let x0 = Infinity, x1 = -1, y0 = Infinity, y1 = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (gray[y][x] >= INK) {
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
  }
  const out = new Uint8Array(98);
  if (x1 < 0) return toHex(out);
  x1 += 1;
  y1 += 1;
  const side = Math.max(x1 - x0, y1 - y0);
  const sx0 = x0 - fdiv(side - (x1 - x0), 2);
  const sy0 = y0 - fdiv(side - (y1 - y0), 2);
  const px = (x, y) => (x >= 0 && x < w && y >= 0 && y < h ? gray[y][x] : 0);

  const box = [];
  for (let v = 0; v < BOX; v++) {
    const row = [];
    const ya = sy0 + fdiv(v * side, BOX);
    const yb = Math.max(sy0 + fdiv((v + 1) * side, BOX), ya + 1);
    for (let u = 0; u < BOX; u++) {
      const xa = sx0 + fdiv(u * side, BOX);
      const xb = Math.max(sx0 + fdiv((u + 1) * side, BOX), xa + 1);
      let s = 0;
      for (let y = ya; y < yb; y++) for (let x = xa; x < xb; x++) s += px(x, y);
      row.push(fdiv(s, (yb - ya) * (xb - xa)));
    }
    box.push(row);
  }
  let S = 0, Sx = 0, Sy = 0;
  for (let v = 0; v < BOX; v++) {
    for (let u = 0; u < BOX; u++) {
      const p = box[v][u];
      S += p;
      Sx += (u + 4) * p;
      Sy += (v + 4) * p;
    }
  }
  let dx = 0, dy = 0;
  if (S > 0) {
    dx = fdiv(2 * (14 * S - Sx) + S, 2 * S);
    dy = fdiv(2 * (14 * S - Sy) + S, 2 * S);
  }
  for (let v = 0; v < BOX; v++) {
    for (let u = 0; u < BOX; u++) {
      const r = v + 4 + dy, c = u + 4 + dx;
      if (r >= 0 && r < FRAME && c >= 0 && c < FRAME && box[v][u] > 127) {
        const i = r * FRAME + c;
        out[i >> 3] |= 1 << (i & 7);
      }
    }
  }
  return toHex(out);
}

// bitsOf returns the 784 input bits of a hex input (for the preview grid).
export function bitsOf(hex) {
  const bits = [];
  for (let i = 0; i < 784; i++) bits.push((parseInt(hex.substr(2 * (i >> 3), 2), 16) >> (i & 7)) & 1);
  return bits;
}

function toHex(bytes) {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}
