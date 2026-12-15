// Draw-a-digit page: canvas -> encode.js -> vm/qeval Classify -> scores.
import { encode, bitsOf } from "./encode.js";

const pad = document.getElementById("pad");
const ctx = pad.getContext("2d", { willReadFrequently: true });
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
if (params.get("rpc")) $("net").value = params.get("rpc");
if (params.get("realm")) $("realm").value = params.get("realm");

// ---- drawing ----
function reset() {
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, pad.width, pad.height);
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 20;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
}
reset();

let drawing = false, last = null, inked = false;
function pos(e) {
  const r = pad.getBoundingClientRect();
  return [(e.clientX - r.left) * (pad.width / r.width), (e.clientY - r.top) * (pad.height / r.height)];
}
pad.addEventListener("pointerdown", (e) => {
  drawing = true;
  last = pos(e);
  pad.setPointerCapture(e.pointerId);
  ctx.beginPath();
  ctx.arc(last[0], last[1], ctx.lineWidth / 2, 0, Math.PI * 2);
  ctx.fillStyle = "#fff";
  ctx.fill();
  inked = true;
});
pad.addEventListener("pointermove", (e) => {
  if (!drawing) return;
  const p = pos(e);
  ctx.beginPath();
  ctx.moveTo(last[0], last[1]);
  ctx.lineTo(p[0], p[1]);
  ctx.stroke();
  last = p;
});
const stop = () => {
  if (drawing) {
    drawing = false;
    preview();
  }
};
pad.addEventListener("pointerup", stop);
pad.addEventListener("pointercancel", stop);

// ---- encoding ----
function grayscale() {
  const { data, width, height } = ctx.getImageData(0, 0, pad.width, pad.height);
  const g = [];
  for (let y = 0; y < height; y++) {
    const row = new Array(width);
    for (let x = 0; x < width; x++) row[x] = data[(y * width + x) * 4]; // red channel: ink is white
    g.push(row);
  }
  return g;
}

function drawBits(hex) {
  const c = $("bits").getContext("2d");
  const img = c.createImageData(28, 28);
  bitsOf(hex).forEach((b, i) => {
    const v = b ? 235 : 0;
    img.data.set([v, v, v, 255], i * 4);
  });
  c.putImageData(img, 0, 0);
}

let currentHex = null;
function preview() {
  currentHex = encode(grayscale());
  drawBits(currentHex);
  const expr = `${$("realm").value}.Classify("${currentHex}")`;
  $("replay").textContent = `gnokey query vm/qeval -remote ${remoteFlag($("net").value)} \\\n  -data '${expr}'`;
  $("copy").disabled = false;
}

// remoteFlag formats an RPC URL for gnokey -remote: https URLs get an
// explicit :443, URLs that already carry a port are used as they are.
function remoteFlag(url) {
  const u = new URL(url);
  return u.port ? url.replace(/\/$/, "") : `${u.protocol}//${u.hostname}:${u.protocol === "https:" ? 443 : 80}`;
}

// ---- query ----
function setStatus(msg, err) {
  $("status").textContent = msg;
  $("status").className = "status" + (err ? " err" : "");
}

// chainError turns a VM panic log into its one-line reason.
function chainError(log) {
  const m = /VM panic: ([^\n]*?)(?:\s+Stacktrace|\n|$)/.exec(log || "") || /panic: ([^\n]*?)(?:\s+Stacktrace|\n|$)/.exec(log || "");
  const why = m ? m[1].trim() : String(log || "unknown error").slice(0, 160);
  const plain = { "vault: bad amount/balance": "That amount is zero, or more than the vault holds." };
  return plain[why] || why;
}
async function qeval(expr) {
  const body = { jsonrpc: "2.0", id: 1, method: "abci_query",
    params: { path: "vm/qeval", data: btoa(expr) } };
  const res = await fetch($("net").value, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify(body) });
  const j = await res.json();
  const rb = j.result?.response?.ResponseBase;
  if (!rb) throw new Error(j.error?.message || "no response");
  if (rb.Error) throw new Error(chainError(rb.Log || JSON.stringify(rb.Error)));
  return atob(rb.Data || "");
}

function showScores(text) {
  const m = text.match(/class=(\d+) scores=([-\d,]+)/);
  if (!m) throw new Error("unexpected answer: " + text);
  const cls = +m[1], scores = m[2].split(",").map(Number);
  $("digit").textContent = cls;
  const lo = Math.min(...scores), hi = Math.max(...scores);
  $("bars").innerHTML = scores.map((s, d) => {
    const w = hi === lo ? 100 : Math.round(((s - lo) / (hi - lo)) * 100);
    return `<div class="bar${d === cls ? " win" : ""}"><span>${d}</span>` +
      `<div class="track"><div class="fill" style="width:${w}%"></div></div><span>${s}</span></div>`;
  }).join("");
}

$("read").addEventListener("click", async () => {
  if (!inked) return setStatus("Draw a digit first.", true);
  preview();
  $("read").disabled = true;
  setStatus("Asking the chain…");
  const t = performance.now();
  try {
    const text = await qeval(`${$("realm").value}.Classify("${currentHex}")`);
    showScores(text);
    setStatus(`Read on-chain in ${Math.round(performance.now() - t)} ms. Same input, same answer, on any node.`);
  } catch (e) {
    setStatus("The query did not complete: " + e.message, true);
  } finally {
    $("read").disabled = false;
  }
});

$("clear").addEventListener("click", () => {
  reset();
  inked = false;
  currentHex = null;
  $("digit").textContent = "·";
  $("bars").innerHTML = "";
  $("replay").textContent = "Draw a digit to see the command.";
  $("copy").disabled = true;
  drawBits("00".repeat(98));
  setStatus("Draw one digit, 0 to 9, large and centred.");
});

$("copy").addEventListener("click", () => navigator.clipboard.writeText($("replay").textContent));
$("net").addEventListener("change", () => currentHex && preview());
drawBits("00".repeat(98));

// ---- collect mode (?collect=1): build a labelled test set of real drawings ----
// Each labelled drawing is kept in this browser (localStorage) as its encoded
// 196-hex input; "Download" saves them as JSON for tools/digits evaluation.
if (params.get("collect")) {
  const KEY = "xorealm-collected";
  const saved = () => JSON.parse(localStorage.getItem(KEY) || "[]");
  const count = () => ($("ncollected").textContent = saved().length);
  $("collect").hidden = false;
  for (let d = 0; d <= 9; d++) {
    const b = document.createElement("button");
    b.textContent = d;
    b.addEventListener("click", () => {
      if (!inked) return setStatus("Draw a digit first.", true);
      const list = saved();
      list.push({ label: d, hex: encode(grayscale()), t: Date.now() });
      localStorage.setItem(KEY, JSON.stringify(list));
      count();
      $("clear").click();
      setStatus(`Saved as ${d}. ${list.length} drawings so far.`);
    });
    $("labels").appendChild(b);
  }
  $("export").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify({ drawings: saved() })], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "xorealm-drawings.json";
    a.click();
  });
  count();
}
