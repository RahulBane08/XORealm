// Animated "how it works" scenes, in the style of the portfolio's SVG scenes:
// one looping clock per scene, step pills that fill while their phase plays,
// a caption per phase, and a still frame per phase for readers who ask for less motion.
// Every number drawn here is the real one from the deployed models and realms.

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const seg = (t, a, b) => { const x = clamp((t - a) / (b - a)); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const lerp = (a, b, k) => a + (b - a) * k;
const pop = (t, at, d = 0.35) => { const x = clamp((t - at) / d); if (x === 0) return 0; return 1 + Math.sin(x * Math.PI) * 0.18 * (1 - x) - Math.pow(1 - x, 3); };
const INK = "#1f1b16";

// ---- small SVG parts (same vocabulary as the portfolio) ----
function box(x, y, w, h, fill, { r = 14, sw = 2.5, shadow = true } = {}) {
  return (shadow ? `<rect x="${x + 3}" y="${y + 4}" width="${w}" height="${h}" rx="${r}" fill="var(--line)"/>` : "") +
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="var(--line)" stroke-width="${sw}"/>`;
}
function text(x, y, s, { size = 13, weight = 700, fill = "var(--ink)", anchor = "middle", mono = false } = {}) {
  return `<text x="${x}" y="${y}" text-anchor="${anchor}" font-size="${size}" font-weight="${weight}" fill="${fill}"` +
    (mono ? ` font-family="var(--mono)"` : ` font-family="var(--body)"`) + `>${s}</text>`;
}
function tag(t, at, x, y, s, color = "var(--paper)", dark = false) {
  const k = pop(t, at);
  if (k <= 0) return "";
  const w = s.length * 7.4 + 20;
  return `<g transform="translate(${x} ${y}) scale(${k})">` +
    `<rect x="${-w / 2 + 2}" y="-10" width="${w}" height="24" rx="12" fill="var(--line)"/>` +
    `<rect x="${-w / 2}" y="-13" width="${w}" height="24" rx="12" fill="${color}" stroke="var(--line)" stroke-width="2"/>` +
    text(0, 4, s, { size: 12, weight: 800, fill: dark ? INK : "var(--ink)", mono: true }) + `</g>`;
}
function node(x, y, r, color, title, sub, glyph) {
  return `<g transform="translate(${x} ${y})"><circle cx="3" cy="4" r="${r}" fill="var(--line)"/>` +
    `<circle r="${r}" fill="${color}" stroke="var(--line)" stroke-width="2.5"/>` +
    (glyph ? text(0, 7, glyph, { size: 20 }) : "") +
    text(0, r + 18, title, { size: 13.5 }) + (sub ? text(0, r + 33, sub, { size: 11, weight: 600, fill: "var(--ink-soft)" }) : "") + `</g>`;
}
function coin(x, y, r = 9, fill = "var(--sun)") {
  return `<g transform="translate(${x} ${y})"><circle cx="1.5" cy="2" r="${r}" fill="var(--line)"/>` +
    `<circle r="${r}" fill="${fill}" stroke="var(--line)" stroke-width="2"/>` + text(0, r * 0.42, "G", { size: r * 1.05, weight: 800, fill: INK }) + `</g>`;
}
const VCOL = { ALLOW: "var(--mint)", REVIEW: "var(--sun)", BLOCK: "var(--coral)" };
function stamp(t, at, x, y, v, scale = 1) {
  const k = pop(t, at, 0.4);
  if (k <= 0) return "";
  return `<g transform="translate(${x} ${y}) rotate(-6) scale(${k * scale})">` + box(-46, -17, 92, 34, VCOL[v], { r: 17 }) +
    text(0, 6, v, { size: 15, weight: 800, fill: INK, mono: true }) + `</g>`;
}

// ---- scene 1: the engine ----
const X = [1, 0, 1, 1, 0, 1, 0, 0], Wt = [1, 1, 1, 0, 0, 1, 0, 1];
const XOR = X.map((b, i) => b ^ Wt[i]);
const DIS = XOR.reduce((a, b) => a + b, 0), AGREE = X.length - DIS, THR = 5, FIRES = AGREE >= THR ? 1 : 0;
const engine = {
  label: "The engine: one neuron, then the whole net",
  color: "coral",
  total: 15,
  phases: [
    { label: "Bits in", start: 0, caption: "Every input becomes bits. A drawn digit is 784 of them, 1 where there is ink. Here, 8 to keep it readable." },
    { label: "XOR", start: 2.4, caption: "A neuron holds one weight bit per input. XOR marks each place where the input and the weight disagree." },
    { label: "Count", start: 5.2, caption: `Count the disagreements (popcount): ${DIS}. So the input agrees with the weights on ${X.length} − ${DIS} = ${AGREE} bits.` },
    { label: "Threshold", start: 7.4, caption: `${AGREE} ≥ threshold ${THR}, so the neuron fires 1. Whole numbers only, no floats: every node on the chain gets the same answer.` },
    { label: "Whole net", start: 9.8, caption: "Stack thousands of them: 784 → 1024 → 1024 → 10. The highest of the 10 final scores is the answer, computed inside the realm." },
  ],
  still: [1.8, 4.8, 7, 9.4, 13.4],
  render(t) {
    const fade = t < 0.3 ? t / 0.3 : t > 14.5 ? (15 - t) / 0.5 : 1;
    const neuron = 1 - seg(t, 9.6, 10.2), net = seg(t, 9.9, 10.5);
    let s = `<svg viewBox="0 0 640 330" role="img" aria-label="${this.label}"><g opacity="${fade}">`;
    if (neuron > 0) {
      s += `<g opacity="${neuron}">`;
      const cx = (i) => 150 + i * 46;
      const rows = [["input", X, 0, 44], ["weights", Wt, 2.4, 104], ["XOR", XOR, 3.2, 176]];
      for (const [name, bits, at, y] of rows) {
        if (t < at) continue;
        s += text(118, y + 25, name, { anchor: "end", size: 13, fill: "var(--ink-soft)" });
        bits.forEach((b, i) => {
          const k = pop(t, at + (name === "XOR" ? i * 0.22 : i * 0.08));
          if (k <= 0) return;
          const fill = name === "XOR" ? (b ? "var(--coral)" : "var(--paper)") : b ? (name === "input" ? "var(--sky)" : "var(--grape)") : "var(--paper)";
          s += `<g transform="translate(${cx(i)} ${y + 20}) scale(${k})">` + box(-17, -17, 34, 34, fill, { r: 9 }) +
            text(0, 6, b, { size: 16, weight: 800, fill: b ? INK : "var(--ink)", mono: true }) + `</g>`;
        });
      }
      // XOR beams from the two rows into the result row
      if (t >= 3.2 && t < 5.4) X.forEach((_, i) => {
        const k = seg(t, 3.2 + i * 0.22, 3.5 + i * 0.22);
        if (k > 0 && k < 1) s += `<circle cx="${cx(i)}" cy="${lerp(144, 190, k)}" r="4" fill="var(--ink)"/>`;
      });
      // the count, then the threshold
      const k1 = pop(t, 5.2);
      if (k1 > 0) {
        const shown = Math.min(DIS, Math.floor(clamp((t - 5.3) / 1.2) * (DIS + 1)));
        s += `<g transform="translate(560 90) scale(${k1})">` + box(-62, -40, 124, 80, "var(--paper-2)") +
          text(0, -16, "disagree", { size: 12, fill: "var(--ink-soft)" }) + text(0, 22, shown, { size: 34, weight: 700, mono: true }) + `</g>`;
        XOR.forEach((b, i) => { if (b && t < 6.6) { const k = seg(t, 5.3 + i * 0.1, 6.3); if (k > 0 && k < 1) s += coin(lerp(cx(i), 560, k), lerp(196, 100, k), 7, "var(--coral)"); } });
      }
      if (t >= 6.4) s += tag(t, 6.4, 560, 162, `agree = ${AGREE}`, "var(--mint)", true);
      const k2 = pop(t, 7.4);
      if (k2 > 0) {
        s += `<g transform="translate(560 236) scale(${k2})">` + box(-62, -34, 124, 68, FIRES ? "var(--mint)" : "var(--paper)") +
          text(0, -10, `${AGREE} ≥ ${THR}?`, { size: 14, weight: 800, fill: INK, mono: true }) +
          text(0, 18, `fires ${FIRES}`, { size: 16, weight: 800, fill: INK }) + `</g>`;
      }
      s += tag(t, 8.2, 330, 300, "integers only → same answer on every node", "var(--sun)", true);
      s += `</g>`;
    }
    if (net > 0) {
      s += `<g opacity="${net}">`;
      const cols = [{ x: 90, n: 6, l: "784 bits in" }, { x: 250, n: 8, l: "1024" }, { x: 410, n: 8, l: "1024" }, { x: 545, n: 10, l: "10 scores" }];
      const ys = (c, i) => 40 + (i + 0.5) * (230 / c.n);
      for (let c = 0; c < 3; c++) for (let i = 0; i < cols[c].n; i++) for (let j = 0; j < cols[c + 1].n; j += 2)
        s += `<line x1="${cols[c].x}" y1="${ys(cols[c], i)}" x2="${cols[c + 1].x}" y2="${ys(cols[c + 1], j)}" stroke="var(--ink-soft)" stroke-width="0.6" opacity="0.35"/>`;
      // a wave of activity sweeps left to right
      const wave = ((t - 10) % 2.4) / 2.4;
      cols.forEach((c, ci) => {
        for (let i = 0; i < c.n; i++) {
          const lit = ci < 3 ? (Math.abs(wave * 3.2 - ci) < 0.5 && (i * 7 + ci * 3) % 3 !== 0) : false;
          const win = ci === 3 && i === 7;
          const fill = win && t > 11 ? "var(--coral)" : lit ? "var(--sun)" : "var(--paper)";
          s += `<circle cx="${c.x}" cy="${ys(c, i)}" r="${ci === 3 ? 8 : 9}" fill="${fill}" stroke="var(--line)" stroke-width="2"/>`;
          if (ci === 3) s += text(c.x + 18, ys(c, i) + 4, i, { size: 11, anchor: "start", mono: true, fill: win ? "var(--ink)" : "var(--ink-soft)", weight: win ? 800 : 600 });
        }
        s += text(c.x, 296, c.l, { size: 12.5 });
      });
      s += tag(t, 11.2, 470, 22, "class 7: the highest score", "var(--coral)", true);
      s += `</g>`;
    }
    return s + `</g></svg>`;
  },
};

// ---- scene 2: the guard ----
const guardScene = {
  label: "The guard: the rules, then a model that can only tighten",
  color: "mint",
  total: 16,
  phases: [
    { label: "Request", start: 0, caption: "Someone asks the lending pool to borrow 5 GNOT." },
    { label: "Rules", start: 1.8, caption: "Hard rules decide before any model: the borrow cap, liquidity, utilisation and the breaker. Here they say ALLOW." },
    { label: "Model", start: 4.2, caption: "Then a model from the Hub scores it. It may raise the verdict, never lower it: ALLOW becomes REVIEW." },
    { label: "Held", start: 6.8, caption: "A REVIEW is held for the council to approve; it expires if nobody does. The receipt names the layer that decided." },
    { label: "Crash", start: 9.4, caption: "The collateral price drops 30% within the hour (the limit is 20%). The breaker trips: the next borrow is BLOCKED before any model runs." },
    { label: "Repay", start: 12.6, caption: "Repay and withdrawals are never blocked, so nobody is trapped while the pool is paused." },
  ],
  still: [1.4, 3.8, 6.4, 9, 12.2, 15],
  render(t) {
    const fade = t < 0.3 ? t / 0.3 : t > 15.5 ? (16 - t) / 0.5 : 1;
    const R = [80, 190], G1 = [250, 190], G2 = [420, 190], V = [565, 190];
    const crash = seg(t, 9.6, 10.6);
    let s = `<svg viewBox="0 0 640 330" role="img" aria-label="${this.label}"><g opacity="${fade}">`;
    // track
    s += `<line x1="${R[0]}" y1="190" x2="${V[0]}" y2="190" stroke="var(--line)" stroke-width="3" stroke-dasharray="3 9" stroke-linecap="round" opacity=".5"/>`;
    s += node(R[0], R[1], 30, "var(--sky)", "Borrower", "borrow 5 GNOT", "🙋");
    // gate 1: rules + breaker
    const tripped = t >= 10.4;
    s += box(G1[0] - 64, G1[1] - 50, 128, 100, tripped ? "var(--coral)" : "var(--paper-2)");
    s += text(G1[0], G1[1] - 24, "RULES", { size: 13, weight: 800, fill: tripped ? INK : "var(--ink)" });
    s += text(G1[0], G1[1] - 6, "cap · liquidity", { size: 11, weight: 600, fill: tripped ? INK : "var(--ink-soft)" });
    s += text(G1[0], G1[1] + 9, "utilisation", { size: 11, weight: 600, fill: tripped ? INK : "var(--ink-soft)" });
    s += text(G1[0], G1[1] + 30, tripped ? "breaker: PAUSED" : "breaker: ok", { size: 12, weight: 800, fill: tripped ? INK : "var(--ink)", mono: true });
    // gate 2: the model
    s += box(G2[0] - 64, G2[1] - 50, 128, 100, "var(--paper-2)");
    s += text(G2[0], G2[1] - 20, "MODEL", { size: 13, weight: 800 });
    s += text(G2[0], G2[1] - 2, "from the Hub", { size: 11, weight: 600, fill: "var(--ink-soft)" });
    s += text(G2[0], G2[1] + 26, "can only tighten", { size: 11.5, weight: 800, fill: "var(--ink)" });
    // price chart above the rules gate
    if (t >= 9.2) {
      const k = pop(t, 9.2);
      s += `<g transform="translate(${G1[0]} 62) scale(${k})">` + box(-90, -40, 180, 76, "var(--paper)") +
        text(-80, -22, "XDEMO price, last hour", { size: 10.5, anchor: "start", weight: 700, fill: "var(--ink-soft)" });
      const pts = Array.from({ length: 21 }, (_, i) => { const f = i / 20; const p = f < 0.5 ? 0 : seg(f, 0.5, 1) * crash; return `${-78 + f * 156},${-6 + p * 30}`; });
      s += `<polyline points="${pts.join(" ")}" fill="none" stroke="var(--coral)" stroke-width="3" stroke-linejoin="round"/>`;
      if (crash > 0.6) s += text(76, 4, "−30%", { size: 12, weight: 800, anchor: "end", fill: "var(--coral)" });
      s += `</g>`;
    }
    // request 1: passes the rules, tightened by the model, held
    if (t < 9.4) {
      const a = seg(t, 0.4, 1.8), b = seg(t, 3.2, 4.2), c = seg(t, 5.8, 6.8);
      const x = t < 3.2 ? lerp(R[0] + 36, G1[0], a) : t < 5.8 ? lerp(G1[0], G2[0], b) : lerp(G2[0], V[0] - 52, c);
      s += coin(x, 190 - 74, 11);
      s += stamp(t, 2.4, G1[0], 270, "ALLOW", 0.8);
      s += stamp(t, 4.9, G2[0], 270, "REVIEW", 0.8);
      if (t > 5.2 && t < 6.6) s += tag(t, 5.2, G2[0], 120, "ALLOW → REVIEW ✓", "var(--sun)", true);
      if (t >= 6.8) {
        const k = pop(t, 6.8);
        s += `<g transform="translate(${V[0]} ${V[1]}) scale(${k})">` + box(-52, -46, 104, 92, "var(--sun)") +
          text(0, -20, "HOLD QUEUE", { size: 11, weight: 800, fill: INK }) + text(0, 4, "council", { size: 12, weight: 700, fill: INK }) +
          text(0, 20, "approves", { size: 12, weight: 700, fill: INK }) + text(0, 36, "or it expires", { size: 10.5, weight: 600, fill: INK }) + `</g>`;
        s += tag(t, 7.6, V[0], 284, "receipt: model tightened", "var(--paper)");
      }
    }
    // request 2 after the crash: stopped at the rules
    if (t >= 10.6 && t < 12.6) {
      const a = seg(t, 10.6, 11.4);
      s += coin(lerp(R[0] + 36, G1[0] - 80, a), 190 - 74, 11);
      s += stamp(t, 11.4, G1[0], 270, "BLOCK", 0.85);
      s += tag(t, 11.6, G2[0], 120, "model never asked", "var(--paper)");
    }
    // repay flows back left, through everything
    if (t >= 12.6) {
      const a = seg(t, 12.8, 14.6);
      s += coin(lerp(V[0] - 20, R[0] + 36, a), 190 + 0, 11, "var(--mint)");
      s += tag(t, 12.9, 330, 120, "repay: always goes through", "var(--mint)", true);
    }
    return s + `</g></svg>`;
  },
};

// ---- scene 3: the model lifecycle ----
const STATIONS = [
  { name: "Publish", glyph: "📦", tag: "SHA-256 pinned", c: "var(--sky)" },
  { name: "Prove", glyph: "✅", tag: "SelfTest + benchmark", c: "var(--mint)" },
  { name: "Shadow", glyph: "👻", tag: "scored, never acts", c: "var(--grape)" },
  { name: "Switch", glyph: "⏳", tag: "live after 100 blocks", c: "var(--sun)" },
  { name: "Operate", glyph: "🛡️", tag: "can only tighten", c: "var(--coral)" },
  { name: "Earn", glyph: "🪙", tag: "per-call fee", c: "var(--sun)" },
];
const life = {
  label: "The model lifecycle, all on-chain",
  color: "sky",
  total: 15,
  phases: [
    { label: "Publish", start: 0, caption: "A creator uploads a model to the Hub. The chain re-hashes the bytes and freezes them; a tampered upload is refused (\"hash mismatch\")." },
    { label: "Prove", start: 2.3, caption: "Anyone runs the model's on-chain test cases, or scores it on a sealed, shared benchmark with a leaderboard. The tic-tac-toe model scored 8/8." },
    { label: "Shadow", start: 4.6, caption: "A candidate runs next to the live model on every decision and is scored, but never acts." },
    { label: "Switch", start: 6.9, caption: "A protocol proposes the new model. It only goes live after a public notice period: 100 blocks in the lending demo." },
    { label: "Operate", start: 9.2, caption: "Live: the rules decide, then the model can only make the verdict stricter." },
    { label: "Earn", start: 11.5, caption: "Every call is counted, and a creator can set a per-call fee. A better version links to the one it replaces." },
  ],
  still: [1.9, 4.2, 6.5, 8.8, 11.1, 14],
  render(t) {
    const fade = t < 0.3 ? t / 0.3 : t > 14.5 ? (15 - t) / 0.5 : 1;
    const xs = STATIONS.map((_, i) => 62 + i * 103), Y = 150;
    let s = `<svg viewBox="0 0 640 300" role="img" aria-label="${this.label}"><g opacity="${fade}">`;
    s += `<line x1="${xs[0]}" y1="${Y}" x2="${xs[5]}" y2="${Y}" stroke="var(--line)" stroke-width="3" stroke-dasharray="3 9" stroke-linecap="round" opacity=".5"/>`;
    const at = (i) => this.phases[i].start;
    STATIONS.forEach((st, i) => {
      const reached = t >= at(i) + 0.6;
      s += node(xs[i], Y, 28, reached ? st.c : "var(--paper)", st.name, "", st.glyph);
      s += tag(t, at(i) + 0.8, xs[i], i % 2 ? 234 : 66, st.tag, st.c, true);
    });
    // the model card travels from station to station
    let i = 0; STATIONS.forEach((_, k) => { if (t >= at(k)) i = k; });
    const nx = i < 5 ? xs[i + 1] : xs[5];
    const k = i < 5 ? seg(t, at(i + 1) - 0.7, at(i + 1)) : 0;
    const x = lerp(xs[i], nx, k);
    s += `<g transform="translate(${x} ${Y - 50})">` + box(-34, -14, 68, 26, "var(--paper-2)", { r: 8 }) +
      text(0, 4, "model", { size: 11.5, weight: 800, mono: true }) + `</g>`;
    if (t >= 7.2 && t < 9.2) {
      const p = clamp((t - 7.2) / 1.8);
      s += `<g transform="translate(${xs[3]} 292)">` + box(-60, -14, 120, 12, "var(--paper)", { r: 6, shadow: false }) +
        `<rect x="-60" y="-14" width="${120 * p}" height="12" rx="6" fill="var(--sun)" stroke="var(--line)" stroke-width="2"/>` + `</g>`;
    }
    return s + `</g></svg>`;
  },
};

// ---- the player: a vanilla port of the portfolio's Loop ----
function mount(el, sc) {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.insertAdjacentHTML("beforeend", `<div class="scene-frame"></div><div class="steps"></div><figcaption></figcaption>`);
  const frame = el.querySelector(".scene-frame"), steps = el.querySelector(".steps"), cap = el.querySelector("figcaption");
  let t = 0, shown = -1, playing = false, still = sc.phases.length - 1;
  const phaseAt = (x) => { let i = 0; sc.phases.forEach((p, k) => { if (x >= p.start) i = k; }); return i; };
  const end = (i) => (i + 1 < sc.phases.length ? sc.phases[i + 1].start : sc.total);
  const pills = sc.phases.map((p, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "step";
    b.innerHTML = `<span class="fill" style="background:var(--${sc.color})"></span><span class="lbl">${p.label}</span>`;
    b.addEventListener("click", () => { if (reduced) { still = i; draw(); } else { t = p.start; draw(); } });
    steps.appendChild(b);
    return b;
  });
  function setPhase(i) {
    shown = i; cap.textContent = sc.phases[i].caption;
    pills.forEach((b, k) => {
      const f = b.querySelector(".fill");
      b.classList.toggle("live", k === i); b.setAttribute("aria-current", k === i ? "step" : "false");
      if (reduced) { f.style.transition = "none"; f.style.transform = `scaleX(${k <= i ? 1 : 0})`; }
      else if (k < i) { f.style.transition = "none"; f.style.transform = "scaleX(1)"; }
      else if (k > i) { f.style.transition = "none"; f.style.transform = "scaleX(0)"; }
    });
  }
  function draw() {
    if (reduced) { frame.innerHTML = sc.render(sc.still[still]); if (still !== shown) setPhase(still); return; }
    frame.innerHTML = sc.render(t);
    const i = phaseAt(t);
    if (i !== shown) setPhase(i);
    const f = pills[i].querySelector(".fill");
    f.style.transition = "none";
    f.style.transform = `scaleX(${clamp((t - sc.phases[i].start) / (end(i) - sc.phases[i].start))})`;
  }
  let last = 0;
  function tick(now) {
    if (!playing) return;
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    t = (t + dt * 0.8) % sc.total;
    draw();
    requestAnimationFrame(tick);
  }
  draw();
  if (reduced) return;
  new IntersectionObserver(([e]) => {
    const want = e.isIntersecting;
    if (want && !playing) { playing = true; last = performance.now(); requestAnimationFrame(tick); }
    else if (!want) playing = false;
  }, { threshold: 0.25 }).observe(el);
}

const SCENES = { engine, guard: guardScene, life };
document.querySelectorAll("figure.scene[data-scene]").forEach((el) => mount(el, SCENES[el.dataset.scene]));

// the flagship cards open their tab
document.querySelectorAll("[data-open]").forEach((b) => b.addEventListener("click", () => {
  document.querySelector(`nav button[data-tab="${b.dataset.open}"]`)?.click();
  document.querySelector("nav")?.scrollIntoView({ behavior: "smooth", block: "start" });
}));
