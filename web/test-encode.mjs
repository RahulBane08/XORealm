// Encoder parity: web/encode.js == tools/encode_digit.py on the shared vectors.
// usage: node web/test-encode.mjs   (from the repo root)
import { readFileSync } from "node:fs";
import { encode } from "./encode.js";

const { vectors } = JSON.parse(readFileSync(new URL("../tools/digit_vectors.json", import.meta.url)));
let bad = 0;
for (const [k, v] of vectors.entries()) {
  const g = Array.from({ length: v.h }, () => new Array(v.w).fill(0));
  for (const [y, x, n, val] of v.runs) for (let i = 0; i < n; i++) g[y][x + i] = val;
  const got = encode(g);
  if (got !== v.hex) {
    bad++;
    console.log(`vector ${k}: mismatch\n got  ${got}\n want ${v.hex}`);
  }
}
console.log(`encoder parity: ${vectors.length - bad}/${vectors.length} match`);
process.exit(bad ? 1 : 0);
