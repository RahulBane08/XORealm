// Model Hub, vault and tic-tac-toe tabs. Every call is a free vm/qeval query;
// nothing here signs a transaction.
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
if (params.get("base")) $("base").value = params.get("base");
const TTT_SHA = "9f481f4914b14e93501f674327fc148f299e220737d54e56506197fe2d5514d9";
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const realm = (name) => `${$("base").value.replace(/\/$/, "")}/${name}`;

// chainError turns a VM panic log into its one-line reason.
function chainError(log) {
  const m = /VM panic: ([^\n]*?)(?:\s+Stacktrace|\n|$)/.exec(log || "") || /panic: ([^\n]*?)(?:\s+Stacktrace|\n|$)/.exec(log || "");
  const why = m ? m[1].trim() : String(log || "unknown error").slice(0, 160);
  const plain = { "vault: bad amount/balance": "That amount is zero, or more than the vault holds." };
  return plain[why] || why;
}
async function qeval(expr) {
  const body = { jsonrpc: "2.0", id: 1, method: "abci_query", params: { path: "vm/qeval", data: btoa(expr) } };
  const res = await fetch($("net").value, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const j = await res.json();
  const rb = j.result?.response?.ResponseBase;
  if (!rb) throw new Error(j.error?.message || "no response");
  if (rb.Error) throw new Error(chainError(rb.Log || JSON.stringify(rb.Error)));
  return atob(rb.Data || "");
}
// values parses a qeval answer like `("a" string)\n(3 int)` into ["a", "3"].
function values(text) {
  return [...text.matchAll(/^\((.*) [\w\[\]\.]+\)$/gm)].map((m) => m[1].replace(/^"(.*)"$/s, "$1"));
}
const replayCmd = (expr) => `gnokey query vm/qeval -remote ${$("net").value.replace(/\/$/, "")}:443 -data '${expr}'`;

// ---- tabs ----
for (const b of document.querySelectorAll("nav button")) {
  b.addEventListener("click", () => {
    document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll(".tab").forEach((t) => (t.hidden = t.id !== b.dataset.tab));
    if (b.dataset.tab === "tab-hub" && !$("models").dataset.loaded) loadHub();
  });
}

// ---- Model Hub ----
async function loadHub() {
  const box = $("models");
  box.innerHTML = `<p class="muted">Reading the Hub…</p>`;
  try {
    const hub = realm("hub");
    const n = +values(await qeval(`${hub}.Count()`))[0];
    const rows = [];
    for (let id = 1; id <= Math.min(n + 5, 60) && rows.length < n; id++) {
      if (values(await qeval(`${hub}.Exists(${id})`))[0] !== "true") continue;
      const [name, sha, bytes, shape] = values(await qeval(`${hub}.Info(${id})`));
      const [title, tag, desc, infmt, labels] = values(await qeval(`${hub}.Listing(${id})`));
      const uses = values(await qeval(`${hub}.Uses(${id})`))[0];
      const fee = values(await qeval(`${hub}.Fee(${id})`))[0];
      const tests = values(await qeval(`${hub}.Tests(${id})`))[0];
      rows.push({ id, name, sha, bytes, shape, title: title || name, tag, desc, infmt, labels, uses, fee, tests });
    }
    box.dataset.loaded = "1";
    box.innerHTML = rows.map((m) => `
      <article class="card">
        <header><span class="tag">${esc(m.tag || "untagged")}</span><h3>${esc(m.title)}</h3></header>
        <p class="muted">${esc(m.desc)}</p>
        <dl>
          <dt>Shape</dt><dd>${esc(m.shape)} · ${esc(m.bytes)} B</dd>
          <dt>Input</dt><dd>${esc(m.infmt)}</dd>
          <dt>Labels</dt><dd>${esc(m.labels)}</dd>
          <dt>SHA-256</dt><dd><code>${esc(m.sha.slice(0, 16))}…</code></dd>
          <dt>Uses · fee</dt><dd>${esc(m.uses)} · ${esc(m.fee)} ugnot</dd>
        </dl>
        <div class="row"><button data-selftest="${m.id}" data-n="${esc(m.tests)}">Run SelfTest (${esc(m.tests)} cases)</button>
          <span class="selftest muted" id="st-${m.id}"></span></div>
        <details><summary>Call it from your realm</summary><pre>import "${esc(realm("hub"))}"

id := hub.ByHash("${esc(m.sha)}")
if id == 0 {
	panic("model not on the hub")
}
scores, class := hub.Use(cross(cur), id, inputHex, ${esc(m.fee)})</pre></details>
      </article>`).join("") || `<p class="muted">No models yet.</p>`;
  } catch (e) {
    box.innerHTML = `<p class="err">The Hub did not answer: ${esc(e.message)}</p>`;
  }
}
$("models").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-selftest]");
  if (!b) return;
  const id = b.dataset.selftest, out = $("st-" + id);
  out.textContent = "running on-chain…";
  try {
    const [passed, ran] = values(await qeval(`${realm("hub")}.SelfTest(${id}, 0, ${b.dataset.n})`));
    out.textContent = `${passed}/${ran} passed`;
    out.className = "selftest " + (passed === ran ? "good" : "bad");
  } catch (err) {
    out.textContent = err.message;
  }
});

// ---- vault: preview a proposal, read and replay receipts ----
$("v-preview").addEventListener("click", async () => {
  const v = realm("apps/vault"), id = +$("v-id").value, to = $("v-to").value.trim(), amt = Math.round(+$("v-amt").value * 1e6);
  $("v-out").textContent = "asking…";
  try {
    const [feat, verdict] = values(await qeval(`${v}.Preview(${id}, "${to}", ${amt})`));
    $("v-out").innerHTML = `<span class="verdict ${verdict}">${esc(verdict)}</span> features <code>${esc(feat)}</code>` +
      `<pre>${esc(replayCmd(`${v}.Preview(${id}, "${to}", ${amt})`))}</pre>`;
  } catch (e) {
    $("v-out").innerHTML = `<span class="err">${esc(e.message)}</span>`;
  }
});
$("v-load").addEventListener("click", async () => {
  const v = realm("apps/vault"), id = +$("v-id").value, out = $("v-receipts");
  out.innerHTML = `<p class="muted">Reading receipts…</p>`;
  const rows = [];
  for (let n = 1; n <= 32; n++) {
    let r;
    try { r = values(await qeval(`${v}.ReceiptInfo(${id}, ${n})`)); } catch { break; }
    const [verdict, outcome, amount, to, feat, scores, cf] = r;
    rows.push(`<tr><td>${n}</td><td><span class="verdict ${esc(verdict)}">${esc(verdict)}</span></td><td>${(+amount / 1e6).toFixed(2)} GNOT</td>` +
      `<td><code>${esc(to.slice(0, 12))}…</code></td><td>${esc(outcome)}</td><td>${esc(scores)}</td>` +
      `<td><button data-replay="${n}">Replay</button> <span id="vr-${n}" class="muted"></span></td></tr>` +
      (cf ? `<tr class="cf"><td></td><td colspan="6">What would change it: ${esc(cf)}</td></tr>` : ""));
  }
  out.innerHTML = rows.length ? `<table><tr><th>#</th><th>Verdict</th><th>Amount</th><th>To</th><th>Outcome</th><th>Scores</th><th></th></tr>${rows.join("")}</table>`
    : `<p class="muted">No receipts for this vault.</p>`;
});
$("v-receipts").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-replay]");
  if (!b) return;
  const n = b.dataset.replay, out = $("vr-" + n);
  try { out.textContent = values(await qeval(`${realm("apps/vault")}.Replay(${+$("v-id").value}, ${n})`))[0]; }
  catch (err) { out.textContent = err.message; }
});

// ---- tic-tac-toe practice board: the Hub's game model through free queries ----
let board = Array(9).fill(0), over = false, tttID = 0;
const LINES = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]];
const winner = (b) => { for (const [a, c, d] of LINES) if (b[a] && b[a] === b[c] && b[c] === b[d]) return b[a]; return 0; };
// inputHex: bit i = X on cell i, bit 9+i = O on cell i, 3 bytes LSB-first (same as the realm's Input).
function inputHex(b) {
  let x = 0;
  b.forEach((c, i) => { if (c === 1) x |= 1 << i; else if (c === 2) x |= 1 << (9 + i); });
  return [0, 1, 2].map((k) => ((x >> (8 * k)) & 255).toString(16).padStart(2, "0")).join("");
}
function drawBoard(scores) {
  $("ttt").innerHTML = board.map((c, i) => `<button data-cell="${i}" ${c || over ? "disabled" : ""} class="${c === 1 ? "x" : c === 2 ? "o" : ""}">` +
    `${c === 1 ? "X" : c === 2 ? "O" : scores ? `<small>${scores[i]}</small>` : ""}</button>`).join("");
}
function tttStatus(msg) { $("t-status").textContent = msg; }
$("ttt").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-cell]");
  if (!b || over) return;
  board[+b.dataset.cell] = 1;
  const end = () => { const w = winner(board); if (w || board.every(Boolean)) { over = true; tttStatus(w === 1 ? "You won." : w === 2 ? "The AI won." : "Draw."); return true; } return false; };
  drawBoard();
  if (end()) return drawBoard();
  tttStatus("The Hub model is thinking…");
  try {
    if (!tttID) tttID = +values(await qeval(`${realm("hub")}.ByHash("${TTT_SHA}")`))[0];
    const hex = inputHex(board);
    const text = values(await qeval(`${realm("hub")}.Eval(${tttID}, "${hex}")`))[0];
    const scores = text.match(/scores=([-\d,]+)/)[1].split(",").map(Number);
    let best = -1;
    for (let i = 0; i < 9; i++) if (!board[i] && (best < 0 || scores[i] > scores[best])) best = i;
    board[best] = 2;
    $("t-replay").textContent = replayCmd(`${realm("hub")}.Eval(${tttID}, "${hex}")`);
    if (!end()) tttStatus(`The AI played cell ${best}. Your move.`);
    drawBoard(scores);
  } catch (err) {
    tttStatus("The query did not complete: " + err.message);
  }
});
$("t-new").addEventListener("click", () => { board = Array(9).fill(0); over = false; tttStatus("You are X. Click a cell."); drawBoard(); });
drawBoard();

loadHub();

// ---- Lending (guard v2) ----
async function loadLend() {
  const lend = realm("apps/lending");
  $("l-pool").textContent = "Reading the pool…";
  try {
    const [sup, bor, util, price, paused, why] = values(await qeval(`${lend}.Pool()`));
    const g = (u) => (Number(u) / 1e6).toFixed(2) + " GNOT";
    $("l-pool").innerHTML = `Supplied ${g(sup)} · borrowed ${g(bor)} · utilisation ${(Number(util) / 100).toFixed(2)}% · XDEMO price ${esc(price)} ugnot per 1000 units<br>` +
      (paused === "true" ? `<strong>Breaker PAUSED</strong>: ${esc(why)}. New borrows are refused until the council resumes.` : "Breaker running.");
    const rows = [];
    for (let n = 1; n <= 64; n++) {
      let r;
      try { r = values(await qeval(`${lend}.Receipt(${n})`)); } catch (e) { break; }
      const [verdict, outcome, reason, model] = r;
      rows.push(`<tr><td>${n}</td><td><span class="verdict ${esc(verdict)}">${esc(verdict)}</span></td><td>${esc(outcome)}</td><td>${esc(reason)}</td><td>${model === "0" ? "rules only" : "hub model " + esc(model)}</td></tr>`);
    }
    $("l-receipts").innerHTML = rows.length
      ? `<table><tr><th>#</th><th>Verdict</th><th>Outcome</th><th>Why</th><th>Model</th></tr>${rows.reverse().join("")}</table>` +
        `<pre>${esc(replayCmd(`${lend}.Receipt(1)`))}</pre>`
      : `<p class="muted">No borrows yet.</p>`;
  } catch (e) {
    $("l-pool").textContent = "Could not read the pool: " + e.message;
  }
}
$("l-load").addEventListener("click", loadLend);

