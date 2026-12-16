/* MissingLink viewer.
   An upright white tree: trunk -> 3 main branches -> 8 groups -> nodes. The nodes are the papers or, with the
   Authors switch, the researchers of the university; in both cases the colour is the group.
   The tree is flat, with a sense of depth: every node has a small depth offset that sets its brightness,
   its size and how much it shifts when the pointer moves.

   What the weights show
     branch thickness   number of nodes the branch carries
     twig thickness     how strongly the paper (or author) belongs to its group, the share shown in the side panel
     distance to hub    the same share: strong members sit close to the centre of their group
     node size          the same share (the number of listed needs is 5 or 6 for every paper, so it says nothing)

   Zoom. At the normal zoom every node is shown. Zooming out merges the nodes of a group into a soft cloud
   that carries only the group's name. Zooming in enlarges the tree around the pointer until
   one group fills the window.

   Researchers of a paper (small white dots) are hidden; they appear while the pointer is over their group.
   Zooming in has two levels: first every paper carries a one-word label; further in, the labels give way
   to the researchers and their names.

   On opening, titles, names and summaries drift toward the root and the tree grows as they arrive.
   An uploaded paper is drawn in by its closest papers. */
'use strict';

const $ = id => document.getElementById(id);
const canvas = $('tree'), ctx = canvas.getContext('2d');
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const FONT = 'Calibri, Carlito, "Avenir Next", "Segoe UI", "Helvetica Neue", Arial, sans-serif';
const GROUP_COLORS = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];
const BG = [8, 10, 15], WHITE = [236, 241, 255], ACCENT = [125, 180, 255];
const G = { trunk: 175, bough: 112, hubNear: 285, hubFar: 420, fan: 112, ring: 37, lookAt: 300, cam: 900 };
const O = [0, G.trunk, 0];

const S = {
  data: null, view: 'lacks', mode: 'papers', nodes: new Map(), papers: [], persons: [], leaves: [], uploads: [], sec: {}, labelRects: [],
  W: 0, H: 0, cx: 0, cy: 0, bx: 0, by: 0, midX: 0, scale: 0.6, zoom: 1, zt: 1, za: [0, 0], merge: 0, pan: [0, 0], mouse: [0, 0], look: [0, 0],
  off: new Set(), yearsOff: new Set(),                 // groups and publication years switched off in the legend
  t0: null, t: 0, now: 0, dt: 16, skip: false, hover: null, selected: null, focusGroup: null, drag: null, ptr: null, rv: {}, det: {}, detG: null,
  T: { arr: {}, v: {}, frags: [], a0: 0, end: 0, tb: {}, tg: {} }, wd: {}, sprites: [], glow: null, clouds: {},
};

/* ---------- small helpers ---------- */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = x => { x = clamp(x); return x * x * (3 - 2 * x); };
const backOut = x => { x = clamp(x); const c = 1.70158; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const len = a => Math.hypot(a[0], a[1], a[2]);
const unit = a => mul(a, 1 / (len(a) || 1));
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const bez = (p0, c, p1, u) => { const k = 1 - u; return [k * k * p0[0] + 2 * k * u * c[0] + u * u * p1[0], k * k * p0[1] + 2 * k * u * c[1] + u * u * p1[1], k * k * p0[2] + 2 * k * u * c[2] + u * u * p1[2]]; };
const ctrl = (p, grand, child, k = 0.42) => add(p, mul(unit(sub(p, grand)), k * len(sub(child, p))));
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const hash = s => { let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 100003; return h / 100003; };
const clip = (s, n) => s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, '') + '…' : s;
const zoomScale = z => z >= 1 ? z : 1 - (1 - z) * 0.1;       // zooming out shrinks the tree only a little; the nodes merge instead

/* ---------- colour ---------- */
const hexRGB = h => { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
const GC = GROUP_COLORS.map(hexRGB);
const css = (c, a) => a == null ? `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})` : `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
const toward = (c, f) => [BG[0] + (c[0] - BG[0]) * f, BG[1] + (c[1] - BG[1]) * f, BG[2] + (c[2] - BG[2]) * f];
const shade = f => css(toward(WHITE, clamp(f)));
const soft = c => { const l = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]; return c.map(x => (x * 0.5 + l * 0.5) * 0.8 + 255 * 0.2); };   // less saturated, lighter
const pale = c => c.map(x => x + (255 - x) * 0.45);
const fogOf = z => clamp(0.88 - 0.2 * z / 100, 0.64, 1);          // far nodes are dimmer
const focus = g => (S.focusGroup == null || S.focusGroup === g ? 1 : 0.25) * (S.off.has(g) ? 0.13 : 1);   // a group switched off in the legend is greyed
const fo = n => focus(n.group) * (0.1 + 0.9 * (n.vis ?? 1)) * (S.spot && !S.spot.ids.has(n.id) ? 0.38 : 1);   // and when another node is selected, unless linked to it
// a node also greys when its year is switched off
const yearOn = n => n.type === 'paper' ? (n.paper.year == null || !S.yearsOff.has(n.paper.year)) : n.papers.some(id => yearOn(S.nodes.get(id)));

function blob(c, stops) {
  const s = document.createElement('canvas'); s.width = s.height = 128;
  const x = s.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [o, a] of stops) g.addColorStop(o, css(c, a));
  x.fillStyle = g; x.fillRect(0, 0, 128, 128);
  return s;
}

/* ---------- nodes ---------- */
function node(id, type, extra) {
  let n = S.nodes.get(id);
  if (!n) { n = { id, type, pop: 0 }; S.nodes.set(id, n); }
  return Object.assign(n, extra || {});
}
function setTarget(n, to) {
  n.from = n.p ? n.p.slice() : to.slice();
  n.p = n.from; n.to = to; n.ts = S.now;
}

function initNodes() {
  node('root', 'joint'); node('top', 'joint');
  for (const V of Object.values(S.data.views)) for (const g of V.groups) {    // a generated tree can have fewer groups or branches
    if (!S.nodes.has('g' + g.id)) node('g' + g.id, 'group');
    if (!S.nodes.has('b' + g.branch)) node('b' + g.branch, 'joint');
  }
  for (const p of S.data.papers) {
    const n = node(p.id, 'paper', { paper: p, depth: (hash(p.id) - 0.5) * 150, singles: [], people: [] });
    S.papers.push(n);
    for (const au of p.authors) if (au.unilu) {
      const q = node('a:' + au.name, 'person', { name: au.name, j: 0, depth: (hash(au.name) - 0.5) * 150 });
      if (!q.papers) { q.papers = []; S.persons.push(q); }
      q.papers.push(p.id); n.people.push(q);
    }
  }
  // In the Papers view every paper carries its own author dots. A researcher with several papers appears once
  // next to each of them, so no line has to cross the tree.
  S.sats = [];
  for (const n of S.papers) n.people.forEach((q, j) => S.sats.push(node('s:' + n.id + ':' + q.name, 'sat', { name: q.name, person: q, host: n, j, papers: q.papers })));
}

/* One word per paper, shown when zoomed in: the word of the title that is rarest across all titles and
   also occurs in the paper's field line or summary. Chosen automatically. */
function shortLabels() {
  const STOP = new Set('about above after again against among based between beyond could during every from have into more most other over same some such than that their them then there these they this through toward towards under until using very what when where which while with within without would study studies analysis approach approaches method methods results paper case novel new first use used evaluation review survey effect effects role evidence data model models system systems research'.split(' '));
  const words = s => (s.toLowerCase().match(/[a-zà-ÿ][a-zà-ÿ-]{3,}/g) || []).filter(w => !STOP.has(w));
  const df = {};
  for (const n of S.papers) for (const w of new Set(words(n.paper.title))) df[w] = (df[w] || 0) + 1;
  for (const n of S.papers) {
    const ctx2 = words(n.paper.field + ' ' + n.paper.summary), seen = {};
    for (const w of ctx2) seen[w] = (seen[w] || 0) + 1;
    let best = '', score = -1;
    for (const w of new Set(words(n.paper.title))) {
      const sc = Math.log(S.papers.length / df[w]) * (1 + Math.min(4, seen[w] || 0)) + w.length * 0.01;
      if (sc > score) { score = sc; best = w; }
    }
    n.label = best ? best[0].toUpperCase() + best.slice(1) : '';
  }
}

/* Order of arrival of the papers during the opening. The pace rises gently towards the end. The whole
   opening takes about 7 to 11 seconds, whatever the number of papers. */
function buildIntro() {
  const T = S.T, r = rng(20261215);
  const ids = S.papers.map(n => n.id);
  for (let i = ids.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [ids[i], ids[j]] = [ids[j], ids[i]]; }
  // The opening is short. With few papers every paper is shown on its way in, about a third of a second apart.
  // With many, the tree still grows paper by paper within the same few seconds, but only some of them send
  // their title, names and summary ahead, so the text stays readable.
  const N = ids.length, SPAN = clamp(0.3 * N, 3, 6.5), FIRST = 2.3, SHOWN = 26, every = Math.max(1, N / SHOWN);
  ids.forEach((id, i) => {
    const f = i / (N - 1 || 1), a = FIRST + SPAN * Math.pow(f, 0.72), fl = 2.2 - 0.6 * f;
    T.arr[id] = a; T.v[id] = 1 - 0.25 * f;
    if (Math.floor(i / every) === Math.floor((i - 1) / every) && i > 0) return;      // this paper arrives without text
    const p = S.nodes.get(id).paper;
    const uni = p.authors.filter(x => x.unilu).map(x => x.name);
    const names = (uni.length ? uni : p.authors.map(x => x.name)).slice(0, 3).join('  ·  ');
    [[clip(p.title, 54), 17, '400', 0, 0.95], [names, 14.5, '400', 0.16, 0.7], [clip(p.summary, 70), 13.5, 'italic 400', 0.3, 0.5]].forEach(([text, size, style, off, ink]) =>
      T.frags.push({ text, size, style, ink, launch: a - fl + off, arrive: a + off, ang: -0.06 + 1.12 * r(), rad: r(), bend: (r() - 0.5) * 2 }));
  });
  T.a0 = FIRST; T.end = FIRST + SPAN + 2.3;                                   // the last paper has grown in by then
}

/* A node that stands for a paper while the nodes are authors: its first author of the university. */
const anchor = id => { const n = S.nodes.get(id); return S.mode === 'papers' ? n : (n.people[0] || S.nodes.get('g' + n.group)); };

/* The groups fan out above the trunk. Each group has a hub; its nodes surround the hub, the strongest
   members closest to it. */
function layout() {
  const V = S.data.views[S.view], T = S.T, authors = S.mode === 'authors';
  for (const n of S.papers) {
    const m = V.papers[n.id];
    Object.assign(n, { group: m.group, branch: V.groups[m.group].branch, member: m.member, m: m.member[m.group], arr: T.arr[n.id], v: T.v[n.id] });
  }
  for (const q of S.persons) {                         // an author: the mean of their papers; the group with most of their papers
    const ps = q.papers.map(id => S.nodes.get(id)), member = V.groups.map((g, k) => ps.reduce((s, n) => s + n.member[k], 0) / ps.length);
    const votes = V.groups.map((g, k) => ps.filter(n => n.group === k).length + member[k] * 0.5);
    const group = votes.indexOf(Math.max(...votes));
    Object.assign(q, { group, branch: V.groups[group].branch, member, m: member[group], arr: Math.min(...ps.map(n => n.arr)), v: ps[0].v });
  }
  S.leaves = authors ? S.persons : S.papers;
  const sizeOf = {}; for (const n of S.leaves) sizeOf[n.group] = (sizeOf[n.group] || 0) + 1;
  const order = [...V.groups].sort((a, b) => a.branch - b.branch || a.id - b.id);
  const wt = g => Math.sqrt(sizeOf[g.id] || 1) + 0.9, total = order.reduce((s, g) => s + wt(g), 0);
  const big = Math.max(1, Math.sqrt(S.leaves.length / 55));                  // a larger set of papers gets a larger tree
  const fan = G.fan * Math.PI / 180, sec = {}, ring = G.ring * (authors ? 0.8 : 1);
  let b0 = -fan;
  order.forEach((g, i) => {
    const span = 2 * fan * wt(g) / total, beta = b0 + span / 2;               // angle from the vertical
    sec[g.id] = { b0, span, beta, rc: (i % 2 ? G.hubFar : G.hubNear) * big, z: (hash('g' + g.id + S.view) - 0.5) * 70, n: sizeOf[g.id] || 0 };
    b0 += span;
  });
  S.sec = sec;
  const at = (beta, r, z) => [r * Math.sin(beta), G.trunk + r * Math.cos(beta), z];
  setTarget(S.nodes.get('root'), [0, 0, 0]); setTarget(S.nodes.get('top'), O);
  T.tb = {}; T.tg = {};
  for (const b of new Set(order.map(g => g.branch))) {
    const gs = order.filter(g => g.branch === b), f = sec[gs[0].id], l = sec[gs[gs.length - 1].id];
    setTarget(S.nodes.get('b' + b), at(clamp((f.b0 + l.b0 + l.span) / 2, -0.95, 0.95), G.bough * big, 0));
  }
  const ms = S.leaves.map(n => n.m), lo = Math.min(...ms), hi = Math.max(...ms);
  for (const g of order) {
    const s = sec[g.id], hub = at(s.beta, s.rc, s.z);
    setTarget(S.nodes.get('g' + g.id), hub);
    const ids = S.leaves.filter(n => n.group === g.id).sort((x, y) => y.m - x.m);
    ids.forEach((n, k) => {
      const r = ring * Math.sqrt(k + 0.9), a = k * 2.39996 + s.beta + g.id;
      n.r = (3.4 + 11 * (n.m - lo) / Math.max(0.01, hi - lo)) * (authors ? 0.78 : 1) * Math.pow(big, 0.7);      // weakest to strongest member
      setTarget(n, [hub[0] + r * Math.cos(a), hub[1] + r * Math.sin(a), s.z + n.depth]);
      T.tb[g.branch] = Math.min(T.tb[g.branch] ?? 1e9, n.arr + 0.45 * n.v); T.tg[g.id] = Math.min(T.tg[g.id] ?? 1e9, n.arr + 0.8 * n.v);
    });
    s.reach = ring * Math.sqrt(ids.length + 0.9) + 30;
  }
  if (!authors) for (const q of S.sats) {                // author dots sit next to their paper, on its outer side
    const P = q.host, hub = S.nodes.get('g' + P.group).to, m = P.people.length;
    const out = Math.atan2(P.to[1] - hub[1], P.to[0] - hub[0]), a = out + (m === 1 ? 0 : (q.j - (m - 1) / 2) * Math.min(0.62, 2.6 / m));
    const d = P.r + 9 + (q.j % 2) * 6;
    setTarget(q, [P.to[0] + d * Math.cos(a), P.to[1] + d * Math.sin(a), P.to[2] + 8]);
  }
  const bd = { x0: -60, x1: 60, y0: -34, y1: 0 };                           // extent of the tree with its labels
  for (const g of order) {
    const s = sec[g.id], hub = S.nodes.get('g' + g.id).to, dx = Math.sin(s.beta), dy = Math.cos(s.beta);
    const side = Math.abs(dx) > 0.35, lx = hub[0] + dx * s.reach, ly = hub[1] + dy * s.reach;
    bd.x0 = Math.min(bd.x0, hub[0] - s.reach, lx); bd.x1 = Math.max(bd.x1, hub[0] + s.reach, lx);
    bd.y0 = Math.min(bd.y0, hub[1] - s.reach); bd.y1 = Math.max(bd.y1, hub[1] + s.reach, ly + (side ? 22 : 62));
  }
  S.bounds = bd;
  S.uploads.forEach((u, i) => {
    if (!u.result) return;
    const r = u.result.views[S.view], n = S.nodes.get(u.id);
    let c = [0, 0, 0];
    for (const nb of r.neighbours) c = add(c, mul(anchor(nb.paper).to, nb.weight));
    if (!r.neighbours.length) c = [0, G.trunk + 60 * (1 + i % 3), 0];              // nothing to attach to: above the trunk
    for (let it = 0; it < 6; it++) for (const P of S.leaves) {               // keep clear of the nodes around it
      const dx = c[0] - P.to[0], dy = c[1] - P.to[1], d = Math.hypot(dx, dy) || 1;
      if (d < 44) { c[0] += dx / d * (44 - d + 1); c[1] += dy / d * (44 - d + 1) + 0.5; }       // clear of the node and its label
    }
    Object.assign(n, { group: r.group, member: r.member, neigh: r.neighbours, r: 7 });
    setTarget(n, [c[0] + 3 * i, c[1], -120]);                              // in front of the tree
  });
}

/* ---------- view ---------- */
function fit() {
  const right = $('panel').hidden ? 0 : 374, left = 60, top = 52, w = S.W - right - left, h = S.H - top - $('legend').offsetHeight, b = S.bounds;   // the zoom control stands at the left
  S.area = [left + 74, top + 12, S.W - right - 14, S.H - $('legend').offsetHeight - 12];                        // where text can be read
  // 150 px are kept free at each side for the group names
  const k = clamp(Math.min((w - 300) / (b.x1 - b.x0), (h - 34) / (b.y1 - b.y0)), 0.25, 1.6);
  G.lookAt = (b.y0 + b.y1) / 2; S.midX = (b.x0 + b.x1) / 2;
  const e = 1 - Math.exp(-S.dt / 160);
  S.scale += (k - S.scale) * e; S.bx += (left + w / 2 - S.bx) * e; S.by += (top + h / 2 - S.by) * e; S.midY = top + h / 2;
  // the zoom follows the wheel smoothly and keeps the point under the pointer in place
  const z0 = S.zoom;
  S.zoom += (S.zt - S.zoom) * (1 - Math.exp(-S.dt / 85));
  if (Math.abs(S.zt - S.zoom) < 0.0005) S.zoom = S.zt;
  const f = zoomScale(S.zoom) / zoomScale(z0);
  if (f !== 1) { S.pan[0] += (S.za[0] - S.bx - S.pan[0]) * (1 - f); S.pan[1] += (S.za[1] - S.by - S.pan[1]) * (1 - f); }
  S.merge = smooth((1 - S.zoom) / 0.42);
  if (S.merge > 0 && !S.drag) { S.pan[0] *= 1 - S.merge * e; S.pan[1] *= 1 - S.merge * e; }    // the merged tree returns to the centre
  S.cx = S.bx + S.pan[0]; S.cy = S.by + S.pan[1];
  S.look[0] += (S.mouse[0] - S.look[0]) * 0.04; S.look[1] += (S.mouse[1] - S.look[1]) * 0.04;
  const yaw = 0.10 * S.look[0] + 0.03 * Math.sin(S.now / 4200), pitch = 0.05 * S.look[1];
  S.cam = { cy: Math.cos(yaw), sy: Math.sin(yaw), cp: Math.cos(pitch), sp: Math.sin(pitch) };
}
function project(p) {
  const c = S.cam, x = p[0] - S.midX, y = p[1] - G.lookAt, z = p[2];
  const x1 = x * c.cy + z * c.sy, z1 = -x * c.sy + z * c.cy;
  const y2 = y * c.cp + z1 * c.sp, z2 = -y * c.sp + z1 * c.cp;
  const s = G.cam / (G.cam + z2) * S.scale * zoomScale(S.zoom);
  return [S.cx + x1 * s, S.cy - y2 * s, s, z2];
}

/* ---------- drawing ---------- */
function strand(p0, c, p1, w0, w1, bright, grow, n) {
  if (grow <= 0) return;
  let a = project(p0);
  for (let i = 1; i <= n; i++) {
    const u = i / n * grow, b = project(bez(p0, c, p1, u));
    ctx.strokeStyle = shade(fogOf((a[3] + b[3]) / 2) * bright);
    ctx.lineWidth = Math.max(0.45, (w0 + (w1 - w0) * u) * (a[2] + b[2]) / 2);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    a = b;
  }
}
function text(s, x, y, size, alpha, align, style, color) {
  if (alpha <= 0.01 || size < 2) return;
  ctx.font = `${style || '400'} ${size}px ${FONT}`; ctx.textAlign = align || 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = css(color || WHITE, alpha); ctx.fillText(s, x, y);
}
/* A label next to a node. It is tried below, above, right and left of the node (or above first), and takes the
   first place where it does not cover a label drawn earlier. If no place is free it is left out, unless forced. */
function putLabel(s, cx, cy, off, size, alpha, style, color, above, force, top) {
  if (alpha <= 0.02 || !s) return;
  ctx.font = `${style || '400'} ${size}px ${FONT}`;
  const w = ctx.measureText(s).width, h = size * 1.15;
  const ring = d => [[cx, cy + d + h / 2, 'center'], [cx, cy - d - h / 2, 'center'], [cx + d + 2, cy, 'left'], [cx - d - 2, cy, 'right']];
  const near = ring(off), cand = above ? [near[1], near[0], near[2], near[3]] : near;
  if (force) cand.push(...ring(off + h + 2));                                  // a label that must be shown may also stand one line further out
  const paint = (x, y, al) => top ? S.topLabels.push({ s, x, y, size, alpha, al, style, color }) : text(s, x, y, size, alpha, al, style, color);
  for (const [x, y, al] of cand) {
    const x0 = al === 'center' ? x - w / 2 : al === 'left' ? x : x - w, b = [x0 - 3, y - h / 2, x0 + w + 3, y + h / 2];
    if (S.boxes.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) continue;
    S.boxes.push(b); paint(x, y, al); return;
  }
  if (force) paint(cand[0][0], cand[0][1], cand[0][2]);
}

/* Labels of the clicked node and of the nodes linked to it are painted last, on a dark edge, so that they stay
   readable above every other text. */
function paintTopLabels() {
  for (const l of S.topLabels) {
    ctx.font = `${l.style || '400'} ${l.size}px ${FONT}`; ctx.textAlign = l.al; ctx.textBaseline = 'middle';
    ctx.lineJoin = 'round'; ctx.lineWidth = 4.5; ctx.strokeStyle = css(BG, 0.92); ctx.strokeText(l.s, l.x, l.y);
    ctx.fillStyle = css(l.color || WHITE, l.alpha); ctx.fillText(l.s, l.x, l.y);
  }
  S.topLabels = [];
}

function sprite(img, x, y, r, alpha) {
  if (alpha <= 0.003 || r <= 0) return;
  ctx.globalAlpha = Math.min(1, alpha); ctx.drawImage(img, x - r, y - r, 2 * r, 2 * r); ctx.globalAlpha = 1;
}
function pathPoint(n, q) {                       // point at share q of the way from the root to node n
  const root = S.nodes.get('root').p, top = S.nodes.get('top').p, B = S.nodes.get('b' + n.branch).p, H = S.nodes.get('g' + n.group).p;
  if (q < 0.26) return bez(root, [7, 68, 0], top, q / 0.26);
  if (q < 0.48) return bez(top, ctrl(top, root, B), B, (q - 0.26) / 0.22);
  if (q < 0.72) return bez(B, ctrl(B, top, H), H, (q - 0.48) / 0.24);
  return bez(H, ctrl(H, B, n.p, 0.22), n.p, (q - 0.72) / 0.28);
}

/* What a group shows when zoomed out: its name on its cloud, and nothing else, so the overview stays easy
   to read. The characteristic words of a group are listed in its side panel. */
function cloud(g) {
  const key = S.view + g.id;
  if (S.clouds[key]) return S.clouds[key];
  const words = g.name.split(' '); let lines = [g.name];
  if (g.name.length > 22 && g.name.split(' · ').length === 2) lines = g.name.split(' · ');     // a name of two subjects: one per line
  else if (g.name.length > 22) {
    let cut = 1, best = 1e9;
    for (let i = 1; i < words.length; i++) { const d = Math.abs(words.slice(0, i).join(' ').length - g.name.length / 2); if (d < best) { best = d; cut = i; } }
    lines = [words.slice(0, cut).join(' '), words.slice(cut).join(' ')];
  }
  const rows = lines.map((s, i) => ({ s, size: 19, style: '600', name: true, y: (i - (lines.length - 1) / 2) * 23 }));
  ctx.font = `600 19px ${FONT}`;
  rows.extent = Math.max(...lines.map(s => ctx.measureText(s).width)) / 2 + 8;
  return (S.clouds[key] = rows);
}

function draw() {
  const t = S.t, now = S.now, T = S.T, V = S.data.views[S.view], M = S.merge, L = S.leaves;
  const sats = S.mode === 'papers' ? S.sats : [];
  const dpr = window.devicePixelRatio || 1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = css(BG); ctx.fillRect(0, 0, S.W, S.H);
  ctx.lineCap = 'round';
  const rootS = project([0, 0, 0]), sc = rootS[2];

  // light on the ground under the tree
  ctx.save(); ctx.translate(rootS[0], rootS[1]); ctx.scale(1, 0.2);
  const gr = ctx.createRadialGradient(0, 0, 0, 0, 0, 430 * sc);
  gr.addColorStop(0, 'rgba(150,175,255,0.16)'); gr.addColorStop(1, 'rgba(150,175,255,0)');
  ctx.fillStyle = gr; ctx.fillRect(-440 * sc, -440 * sc, 880 * sc, 880 * sc); ctx.restore();

  // how far each part has grown
  const gT = clamp((t - T.a0) / 0.5), gB = {}, gG = {}, cB = {}, cG = {};
  let arrived = 0;
  for (const g of V.groups) { gG[g.id] = clamp((t - (T.tg[g.id] ?? 1e9)) / 0.4); gB[g.branch] = Math.max(gB[g.branch] || 0, clamp((t - (T.tb[g.branch] ?? 1e9)) / 0.4)); }
  for (const n of L) {
    const tw = n.arr + 1.15 * n.v;
    n.ready = tw + 0.45 * n.v; n.grow = clamp((t - tw) / (0.45 * n.v)); n.pop = (t < n.ready ? 0 : backOut((t - n.ready) / 0.4)) * (1 - M);
    if (t >= n.arr) { arrived++; cB[n.branch] = (cB[n.branch] || 0) + 1; cG[n.group] = (cG[n.group] || 0) + 1; }
  }
  for (const q of sats) q.pop = smooth((t - q.host.ready - 0.2 - 0.06 * q.j) / 0.4) * q.show * (1 - M);
  const N = L.length, ease = (k, target) => (S.wd[k] = (S.wd[k] ?? 0) + (target - (S.wd[k] ?? 0)) * 0.1);

  // aura: wide, pale light around every node, in the colours of the groups it belongs to;
  // when zoomed out, one cloud per group instead
  ctx.globalCompositeOperation = 'lighter';
  for (const n of L) if (n.pop > 0) n.member.forEach((w, k) => { if (w >= 0.1) sprite(S.sprites[k], n.sx, n.sy, 165 * n.sc, (S.mode === 'authors' ? 0.07 : 0.13) * w * Math.min(1, n.pop) * fo(n)); });
  if (M > 0.01) for (const g of V.groups) { const H = S.nodes.get('g' + g.id); const R = 120 + 16 * Math.sqrt(S.sec[g.id].n), al = M * gG[g.id] * focus(g.id); sprite(S.sprites[g.id], H.sx, H.sy, R * 1.5, 0.75 * al); sprite(S.sprites[g.id], H.sx, H.sy, R * 0.75, 0.7 * al); }
  for (const u of S.uploads) if (u.state === 'placed' && !u.off) { const n = S.nodes.get(u.id); n.member.forEach((w, k) => { if (w >= 0.1) sprite(S.sprites[k], n.sx, n.sy, 190 * n.sc, 0.2 * w); }); }
  ctx.globalCompositeOperation = 'source-over';

  // branches, far ones first
  const items = [], root = S.nodes.get('root').p, top = S.nodes.get('top').p;
  const wT = 4 + 12 * ease('t', arrived / N);
  items.push([200, () => strand(root, [7, 68, 0], top, wT * 1.25, wT * 0.8, 1, gT, 12)]);
  for (const b of new Set(V.groups.map(g => g.branch))) {
    const B = S.nodes.get('b' + b), w = 2.5 + 17 * ease('b' + b, (cB[b] || 0) / N);
    items.push([150, () => strand(top, ctrl(top, root, B.p), B.p, w, w * 0.82, 0.98, gB[b], 10)]);
  }
  for (const g of V.groups) {
    const H = S.nodes.get('g' + g.id), B = S.nodes.get('b' + g.branch), w = 1.8 + 17 * ease('g' + g.id, (cG[g.id] || 0) / N);
    items.push([100 + H.z, () => strand(B.p, ctrl(B.p, top, H.p), H.p, w, w * 0.7, 0.95 * focus(g.id), gG[g.id], 12)]);
  }
  if (M < 0.97) for (const n of L) {
    if (n.grow <= 0) continue;
    const H = S.nodes.get('g' + n.group), B = S.nodes.get('b' + n.branch), w = (0.5 + 2.9 * n.m * n.m) * (S.mode === 'authors' ? 0.7 : 1) * (1 - M);
    items.push([n.z, () => strand(H.p, ctrl(H.p, B.p, n.p, 0.22), n.p, w, w * 0.6, (0.42 + 0.55 * n.m) * fo(n) * (1 - M), n.grow, 7)]);
    if (n.pop > 0.02 && S.selected === n) n.member.forEach((w2, k) => {      // only for the clicked node
      if (k === n.group || w2 < 0.25) return;
      items.push([n.z + 1, () => {                                           // dotted line to a second group
        const a = S.nodes.get('g' + k);
        ctx.strokeStyle = css(soft(GC[k]), (0.18 + 0.5 * w2) * n.fog * Math.min(1, n.pop) * (S.focusGroup == null || S.focusGroup === k || S.focusGroup === n.group ? 1 : 0.2));
        ctx.lineWidth = 1; ctx.setLineDash([2, 5]);
        ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.quadraticCurveTo((a.sx + n.sx) / 2, (a.sy + n.sy) / 2 - 18 * n.sc, n.sx, n.sy); ctx.stroke(); ctx.setLineDash([]);
      }]);
    });
  }
  for (const q of sats) if (q.pop > 0.02) {
    const P = q.host;
    items.push([q.z, () => { ctx.strokeStyle = css(WHITE, 0.3 * q.fog * q.pop * fo(P)); ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(P.sx, P.sy); ctx.lineTo(q.sx, q.sy); ctx.stroke(); }]);
  }
  for (const u of S.uploads) if (u.state === 'placed' && !u.off) {
    const n = S.nodes.get(u.id), H = S.nodes.get('g' + n.group), B = S.nodes.get('b' + V.groups[n.group].branch);
    const lively = now - u.tP < 9000 || S.selected === n;
    items.push([-200, () => {
      strand(H.p, ctrl(H.p, B.p, n.p, 0.3), n.p, 2.4, 1.6, 1, clamp((now - u.tP) / 1100), 12);
      if (false) for (const nb of n.neigh) {                                  // links are drawn only for a clicked paper (see drawSpotlight)
        const P = anchor(nb.paper);
        ctx.strokeStyle = css(WHITE, (lively ? 0.16 + 0.6 * nb.weight : 0.07 + 0.3 * nb.weight));
        ctx.lineWidth = 0.7 + 2.4 * nb.weight; ctx.setLineDash([4, 6]); ctx.lineDashOffset = lively ? now / 50 : 0;
        ctx.beginPath(); ctx.moveTo(P.sx, P.sy); ctx.lineTo(n.sx, n.sy); ctx.stroke(); ctx.setLineDash([]);
      }
    }]);
  }
  items.sort((a, b) => b[0] - a[0]);
  for (const it of items) it[1]();
  drawSpotlight(now);

  // small researcher dots and the nodes, far ones first
  const marks = [...sats.filter(q => q.pop > 0.02), ...L.filter(n => n.pop > 0.01)].sort((a, b) => b.z - a.z);
  for (const n of marks) {
    if (n.type === 'sat') {
      const P = n.host;
      const near = S.hover === n || S.hover === P || S.selected === P || S.selected === n.person;
      ctx.fillStyle = css(WHITE, (near ? 1 : 0.62 * fo(P)) * n.fog * Math.min(1, n.pop));
      ctx.beginPath(); ctx.arc(n.sx, n.sy, Math.max(0.1, (n.papers.length > 1 ? 3.1 : 1.8) * n.sc), 0, 6.2832); ctx.fill();
      continue;
    }
    const r = Math.max(0.1, n.r * n.sc * n.pop / Math.sqrt(Math.max(1, S.zoom))), f = n.fog * fo(n), c = GC[n.group];   // zoomed in, nodes grow less than the distances
    const gd = ctx.createRadialGradient(n.sx - r * 0.35, n.sy - r * 0.4, r * 0.05, n.sx, n.sy, r);      // soft light from the upper left
    gd.addColorStop(0, css(toward(c.map(x => x + (255 - x) * 0.6), f))); gd.addColorStop(1, css(toward(c, f)));
    ctx.fillStyle = gd; ctx.beginPath(); ctx.arc(n.sx, n.sy, r, 0, 6.2832); ctx.fill();
    if (S.selected === n || S.hover === n) { ctx.strokeStyle = css(WHITE, 0.9); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(n.sx, n.sy, r + 4, 0, 6.2832); ctx.stroke(); }
  }

  // light running up the tree with each arrival, and down from an uploaded paper
  ctx.globalCompositeOperation = 'lighter';
  if (t < T.end + 2) for (const n of S.papers) {
    const q = (t - n.arr) / (1.6 * n.v), tip = S.mode === 'papers' ? n : anchor(n.id);
    if (q > 0 && q < 1 && tip.p) { const p = project(pathPoint(tip.type === 'group' ? L[0] : tip, q)); sprite(S.glow, p[0], p[1], 15 * p[2], 0.95 * Math.sqrt(Math.sin(Math.PI * q))); }
  }
  for (const u of S.uploads) if (u.state === 'placed' && !u.off) {
    const n = S.nodes.get(u.id), H = S.nodes.get('g' + n.group);
    for (let k = 0; k < 3; k++) {
      const q = ((now - u.tP) / 1000 - 0.9 - 0.8 * k) / 1.7;
      if (q <= 0 || q >= 1) continue;
      const via = L.find(P => P.group === n.group) || L[0];
      const p = q < 0.28 ? project(mix(n.p, H.p, q / 0.28)) : project(pathPoint(via, 0.72 * (1 - (q - 0.28) / 0.72)));
      sprite(S.glow, p[0], p[1], 17 * p[2], Math.sqrt(Math.sin(Math.PI * q)));
    }
  }
  ctx.globalCompositeOperation = 'source-over';

  // uploaded papers that have settled
  for (const u of S.uploads) if (u.state === 'placed' && !u.off) {
    const n = S.nodes.get(u.id), age = (now - u.tP) / 1000, lively = age < 9 || S.selected === n;
    for (let i = 0; i < (lively ? 3 : 1); i++) {
      const ph = (now / (lively ? 1900 : 4200) + i / 3) % 1;
      ctx.strokeStyle = css(WHITE, (1 - ph) * (lively ? 0.4 : 0.18)); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(n.sx, n.sy, (9 + ph * (lively ? 48 : 24)) * n.sc, 0, 6.2832); ctx.stroke();
    }
    ctx.fillStyle = css(WHITE); ctx.beginPath(); ctx.arc(n.sx, n.sy, 6.5 * n.sc, 0, 6.2832); ctx.fill();
    ctx.strokeStyle = css(GC[n.group]); ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(n.sx, n.sy, 10 * n.sc, 0, 6.2832); ctx.stroke();
    text(u.file, n.sx, n.sy - 26 * n.sc, 14.5, 0.97, 'center', '400', WHITE);
  }

  // names of the groups: outside the crown at the normal zoom, on the group's cloud when zoomed out
  S.labelRects = []; S.boxes = [];
  let nameFit = 1.1;                                                         // one text size for all groups: what the most crowded pair allows
  if (M > 0.02) for (const g of V.groups) for (const o of V.groups) if (o.id > g.id) {
    const A = S.nodes.get('g' + g.id), Bn = S.nodes.get('g' + o.id);
    if (Math.abs(A.sy - Bn.sy) < 50) nameFit = Math.min(nameFit, Math.abs(A.sx - Bn.sx) * 0.94 / (cloud(g).extent + cloud(o).extent));
  }
  nameFit = clamp(nameFit, 0.7, 1.1);
  // One name per group. It stands outside the crown at the normal zoom and glides onto the group's cloud
  // when zooming out, so it is never shown twice.
  // Zoomed in, the place of a name is often outside the view. The name is then kept at the nearest edge for as
  // long as part of its group is in view, so one can always read which group the papers on screen belong to.
  const e = smooth(M), area = S.area, kept = [];
  for (const g of V.groups) {
    const s = S.sec[g.id], H = S.nodes.get('g' + g.id), lf = (S.focusGroup == null || S.focusGroup === g.id ? 1 : 0.3) * (S.off.has(g.id) ? 0.3 : 1), a = gG[g.id] * lf;
    if (a <= 0.01) continue;
    const dir = [Math.sin(s.beta), Math.cos(s.beta)];
    const p = project([H.p[0] + dir[0] * s.reach, H.p[1] + dir[1] * s.reach, H.p[2]]);
    const align = dir[0] > 0.35 ? 'left' : dir[0] < -0.35 ? 'right' : 'center', sx = align === 'left' ? 1 : align === 'right' ? -1 : 0;
    const rows = cloud(g), n = rows.length;                                   // the name, split into one or two lines
    const fsOut = 16.5, lh = 20, fs = fsOut + (19 * nameFit - fsOut) * e, style = e > 0.5 ? '600' : '500';
    let yOut = p[1] - (sx ? (n - 1) * lh / 2 : (n - 1) * lh + 4), xOut = p[0] + sx * 4, al = a;
    if (e < 0.5) {
      ctx.font = `500 ${fsOut}px ${FONT}`;
      const wide = Math.max(...rows.map(b => ctx.measureText(b.s).width)), high = n * lh;
      const bx0 = sx > 0 ? xOut : sx < 0 ? xOut - wide : xOut - wide / 2, by0 = yOut - lh / 2;
      let nx = clamp(bx0, area[0], Math.max(area[0], area[2] - wide)), ny = clamp(by0, area[1], Math.max(area[1], area[3] - high));
      const moved = smooth(Math.hypot(nx - bx0, ny - by0) / 40);
      if (moved > 0) {
        const R = s.reach * H.sc, out = Math.hypot(H.sx - clamp(H.sx, area[0], area[2]), H.sy - clamp(H.sy, area[1], area[3]));   // how far the group itself is outside the view
        al = a * (1 - moved * smooth((out - R * 0.12) / 60));                   // it leaves soon after the middle of the group has left the view
        for (const r of kept) if (nx < r[2] + 10 && nx + wide > r[0] - 10 && ny < r[3] + 4 && ny + high > r[1] - 4)             // two names at the same edge: one steps aside
          ny = clamp(ny + high / 2 > (r[1] + r[3]) / 2 ? r[3] + 5 : r[1] - high - 5, area[1], Math.max(area[1], area[3] - high));
        if (al > 0.02) { ctx.fillStyle = css(BG, 0.74 * moved * al * (1 - 2 * e)); ctx.fillRect(nx - 8, ny - 3, wide + 16, high + 6); }       // a dark plate keeps it readable over the tree
      }
      if (al > 0.02) kept.push([nx, ny, nx + wide, ny + high]);
      xOut += nx - bx0; yOut += ny - by0;
    }
    if (al <= 0.01) continue;
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    rows.forEach((b, k) => {
      ctx.font = `500 ${fsOut}px ${FONT}`;
      const w = ctx.measureText(b.s).width, cxOut = xOut + sx * w / 2;         // centre of the line when it stands outside
      const cx = cxOut + (H.sx - cxOut) * e, cy = yOut + k * lh + (H.sy + b.y * nameFit - (yOut + k * lh)) * e;
      text(b.s, cx, cy, fs, al, 'center', style);
      const half = ctx.measureText(b.s).width / 2;
      x0 = Math.min(x0, cx - half); x1 = Math.max(x1, cx + half); y0 = Math.min(y0, cy - fs * 0.6); y1 = Math.max(y1, cy + fs * 0.6);
    });
    S.labelRects.push({ g: g.id, x0: x0 - 6, x1: x1 + 6, y0: y0 - 4, y1: y1 + 4 });
    S.boxes.push([x0 - 4, y0 - 2, x1 + 4, y1 + 2]);
  }

  // Labels of papers and names of researchers. Places are given out in this order: the clicked node and its
  // authors, then the nodes linked to it and their authors, then everything else. While a node is clicked, all
  // other text is dimmed.
  S.topLabels = [];
  const sel = S.selected, lit = n => !!(S.spot && S.spot.ids.has(n.id)), zr = n => n.r * n.sc / Math.sqrt(Math.max(1, S.zoom));
  const own = n => sel === n || (sel && sel.type === 'person' && n.type === 'paper' && sel.papers.includes(n.id) && S.mode === 'papers');
  const rank = n => own(n) ? 2 : lit(n) ? 1 : 0, hush = S.spot || (sel && sel.type === 'person') ? 0.4 : 1;
  for (const n of L) if (n.pop > 0.5 && n.sx != null) {                      // no text on top of a node; the clicked node gets extra room
    const r = zr(n) + (own(n) ? 9 : lit(n) ? 6 : 2);
    S.boxes.push([n.sx - r, n.sy - r, n.sx + r, n.sy + r]);
  }
  const paperLabel = n => {
    const k = rank(n), a = k ? 1 : S.near1 * (S.det[n.group] ?? 0) * hush;    // one word per paper, in the group being looked at
    if (n.pop > 0.9) putLabel(n.label, n.sx, n.sy, zr(n) + (k === 2 ? 10 : k ? 7 : 3), k === 2 ? 15 : 14, 0.97 * a * (k ? 1 : fo(n)), '600', WHITE, false, k > 0, k > 0);
  };
  const dotName = q => {
    if (q.pop < 0.9) return;
    const k = Math.max(rank(q.host), sel === q.person ? 2 : 0);
    if (S.hover === q || k) putLabel(q.name, q.sx, q.sy, 5, 13.5, 0.97, '400', WHITE, true, S.hover === q || k === 2, true);   // always shown for the clicked node; for linked nodes only where there is room
    else if (S.hover === q.host) putLabel(q.name, q.sx, q.sy, 5, 12.5, Math.max(0.55, 0.7 * S.near), '400', WHITE, true);          // faint while only hovering
    else if (S.near > 0.02) putLabel(q.name, q.sx, q.sy, 5, 13, 0.97 * S.near * (S.det[q.host.group] ?? 0) * hush, '400', WHITE, true);
  };
  if (S.mode === 'papers') {
    for (const k of [2, 1, 0]) {
      if (k || S.near1 > 0.02) for (const n of [...L].sort((a, b) => b.m - a.m)) if (rank(n) === k) paperLabel(n);
      for (const q of sats) if (Math.max(rank(q.host), sel === q.person ? 2 : 0) === k) dotName(q);
    }
  } else {
    // Names of the authors. There are far fewer authors than papers, so the names are shown from the whole-tree
    // level on, in every group, as many as fit: the authors with the most papers first. Zooming in makes room
    // for the rest. They leave only when the groups merge into clouds.
    const za = 1 - M;
    for (const k of [2, 1, 0]) for (const q of [...L].sort((a, b) => b.papers.length - a.papers.length || b.m - a.m)) {
      const mine = S.hover === q || sel === q, r = mine ? 2 : lit(q) ? 1 : 0;
      if (r === k && q.pop > 0.9 && (r || za > 0.02)) putLabel(q.name, q.sx, q.sy, zr(q) + 3, r === 2 ? 14 : 13.5, r ? 0.97 : 0.94 * za * fo(q) * hush, r ? '600' : '400', WHITE, true, r > 0, r > 0);
    }
  }
  paintTopLabels();

  // the root
  ctx.globalCompositeOperation = 'lighter';
  sprite(S.glow, rootS[0], rootS[1], (t < T.a0 ? 24 + 4 * Math.sin(now / 500) : 13) * sc, t < T.a0 ? 0.9 : 0.3);
  ctx.globalCompositeOperation = 'source-over';
  text('uni.lu', rootS[0], rootS[1] + 22, 15.5, 0.96, 'center', '500');

  drawIntro(rootS);
  drawUploads();
}

/* Titles, names and summaries drift to the root. */
function drawIntro(rootS) {
  const t = S.t, T = S.T;
  if (t > T.end) return;
  const right = $('panel').hidden ? 0 : 374, w = S.W - right, mid = 52 + (S.H - 52) * 0.56;
  for (const f of T.frags) {
    if (t < f.launch || t > f.arrive) continue;
    const u = (t - f.launch) / (f.arrive - f.launch), e = Math.pow(u, 2.5), a = Math.PI * (1 + f.ang);
    const x0 = clamp(w / 2 + Math.cos(a) * w * (0.26 + 0.2 * f.rad), 170, Math.max(171, w - 170));
    const y0 = clamp(mid + Math.sin(a) * S.H * (0.22 + 0.2 * f.rad), 82, S.H - 60);
    const dx = rootS[0] - x0, dy = rootS[1] - y0, side = Math.sin(Math.PI * e) * 46 * f.bend, d = Math.hypot(dx, dy) || 1;
    const x = x0 + dx * e - dy / d * side, y = y0 + dy * e + dx / d * side;
    text(f.text, x, y, f.size * (1 - 0.78 * e), f.ink * clamp(u / 0.14) * (1 - smooth((u - 0.82) / 0.18)), 'center', f.style);
  }
  if (t < T.end - 2.5) text('Click to skip', (S.W - right) / 2, S.H - 16, 13, 0.3 * clamp(t / 1.5));
}

/* An uploaded paper: it waits at the side while it is read, then its closest papers draw it in. */
function drawUploads() {
  const now = S.now, right = $('panel').hidden ? 0 : 374;
  S.uploads.forEach((u, i) => {
    if (u.state === 'placed' || u.off) return;
    const home = u.home || [S.W - right - 120, 150 + 74 * i], n = S.nodes.get(u.id);
    let pos = home, e = 0;
    if (u.state === 'floating' || u.state === 'reading') {
      // An upload that has no place yet: while the model reads it ('reading') it drifts above the tree and now and
      // then tries a link to a paper nearby. When its place is known ('floating'), it is drawn in from where it is.
      const a = S.area, tt = (now - u.tF) / 1000, ph = 2.1 * i + 0.7;
      pos = [(a[0] + a[2]) / 2 + (a[2] - a[0]) * 0.34 * Math.sin(tt * 0.31 + ph) * (0.72 + 0.28 * Math.sin(tt * 0.17 + 2 * ph)),
             (a[1] + a[3]) / 2 - 30 + (a[3] - a[1]) * 0.3 * Math.sin(tt * 0.43 + 1.7 * ph)];
      const near = S.leaves.filter(P => P.pop > 0.5 && P.sx != null).map(P => [Math.hypot(P.sx - pos[0], P.sy - pos[1]), P]).sort((p, q) => p[0] - q[0]).slice(0, 5);
      const slot = now / 1300 + 0.37 * i, turn = Math.floor(slot), fr = slot - turn;
      if (near.length) {                                                      // one tentative link per turn: it reaches out, touches, and lets go
        const P = near[Math.floor(hash('float' + i + ':' + turn) * near.length)][1], al = Math.sin(Math.PI * fr), reach = smooth(fr / 0.45);
        ctx.strokeStyle = css(WHITE, 0.5 * al); ctx.lineWidth = 1.1; ctx.setLineDash([3, 6]); ctx.lineDashOffset = -now / 40;
        ctx.beginPath(); ctx.moveTo(pos[0], pos[1]); ctx.lineTo(pos[0] + (P.sx - pos[0]) * reach, pos[1] + (P.sy - pos[1]) * reach); ctx.stroke(); ctx.setLineDash([]);
        if (reach > 0.98) { ctx.strokeStyle = css(WHITE, 0.55 * al); ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(P.sx, P.sy, ((P.r || 6) + 5) * P.sc, 0, 6.2832); ctx.stroke(); }
      }
      if (S.t >= S.T.end + 0.6 + (S.skip ? 0 : 0.8 * i)) {                     // the tree stands
        if (u.state === 'floating' && u.result && n.sx != null) { u.home = pos; u.state = 'absorbing'; u.tA = now; }
      }
    }
    if (u.state === 'absorbing') {
      const q = clamp((now - u.tA) / 5600);
      e = Math.pow(smooth(q), 1.7);                                           // slow start, then faster
      const dx = n.sx - home[0], dy = n.sy - home[1], d = Math.hypot(dx, dy) || 1, side = Math.sin(Math.PI * e) * 50;
      pos = [home[0] + dx * e + dy / d * side, home[1] + dy * e - dx / d * side];
      const reach = smooth(q / 0.22);
      for (const nb of n.neigh) {                                             // lines of attraction from the closest papers
        const P = anchor(nb.paper), tip = [P.sx + (pos[0] - P.sx) * reach, P.sy + (pos[1] - P.sy) * reach];
        ctx.strokeStyle = css(WHITE, 0.14 + 0.62 * nb.weight); ctx.lineWidth = 0.7 + 2.6 * nb.weight;
        ctx.setLineDash([4, 6]); ctx.lineDashOffset = now / 45;
        ctx.beginPath(); ctx.moveTo(P.sx, P.sy); ctx.lineTo(tip[0], tip[1]); ctx.stroke(); ctx.setLineDash([]);
        ctx.strokeStyle = css(WHITE, 0.25 + 0.5 * nb.weight); ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(P.sx, P.sy, ((P.r || 6) + 5 + 2 * Math.sin(now / 280)) * P.sc, 0, 6.2832); ctx.stroke();
      }
      u.frags.forEach((f, k) => {                                             // its own text runs ahead into the tree
        const v = (now - u.tA - 500 - k * 430) / 1700;
        if (v <= 0 || v >= 1) return;
        if (!n.neigh.length) return;
        const P = anchor(n.neigh[k % n.neigh.length].paper), ev = Math.pow(v, 2.2);
        text(f, pos[0] + (P.sx - pos[0]) * ev, pos[1] + (P.sy - pos[1]) * ev - 22 * (1 - ev), 14 * (1 - 0.7 * ev), 0.85 * clamp(v / 0.15) * (1 - smooth((v - 0.8) / 0.2)));
      });
      if (q >= 1) { u.state = 'placed'; u.tP = now; n.pop = 1; }
    }
    ctx.globalCompositeOperation = 'lighter';
    const R = 120 - 70 * e;
    if (u.result && n.member) n.member.forEach((w, k) => { if (w >= 0.1) sprite(S.sprites[k], pos[0], pos[1], R, 0.45 * w); });
    else sprite(S.glow, pos[0], pos[1], R * 0.6, 0.25);
    ctx.globalCompositeOperation = 'source-over';
    for (let k = 0; k < 3; k++) {
      const ph = (now / 1700 + k / 3) % 1;
      ctx.strokeStyle = css(WHITE, (1 - ph) * 0.45); ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.arc(pos[0], pos[1], 9 + ph * (58 - 34 * e), 0, 6.2832); ctx.stroke();
    }
    ctx.fillStyle = css(WHITE); ctx.beginPath(); ctx.arc(pos[0], pos[1], 7, 0, 6.2832); ctx.fill();
    if (u.state === 'reading') {                                               // how far the model is, as an estimate: a ring that fills, and a percentage
      const share = waitShare(u.wait, u.tF);
      ctx.strokeStyle = css(ACCENT, 0.95); ctx.lineWidth = 2.4; ctx.beginPath(); ctx.arc(pos[0], pos[1], 15, -1.5708, -1.5708 + 6.2832 * share); ctx.stroke();
      text(u.file + '   ' + Math.round(100 * share) + '%', pos[0], pos[1] - 28, 14.5, 0.95);
    } else text(u.file, pos[0], pos[1] - 26, 14.5, 0.95);
  });
}

/* The links of the selected node, drawn vividly while it is selected.
   A paper: the papers that have something close to what it lacks (solid), and the papers that lack something
   close to what it has (dashed). An uploaded paper: the six papers its text is closest to. */
function spotlight() {
  const s = S.selected, w = sim => clamp((sim - 0.6) / 0.17, 0.18, 1);
  const author = s && s.type === 'person' && S.mode === 'authors';
  if (!s || !(s.type === 'paper' || author || (s.type === 'upload' && s.neigh && s.upload.state === 'placed' && !s.upload.off))) return null;
  const from = s.type === 'paper' ? anchor(s.id) : s;
  const mine = author ? s.papers.map(id => S.nodes.get(id).paper) : [];          // a clicked author: the links of all their papers
  const src = s.type === 'upload' ? s.upload.result : author ? { fills: mine.flatMap(q => q.fills || []), helps: mine.flatMap(q => q.helps || []) } : s.paper;
  const rows = s.type === 'upload' && !(src.fills && src.fills.length) ? s.neigh.map(nb => ({ to: anchor(nb.paper), w: clamp(0.25 + nb.weight * 1.6), kind: 'pull' }))
    : [...(src.fills || []).map(l => ({ to: anchor(l.paper), w: w(l.sim), kind: 'fills' })), ...(src.helps || []).map(l => ({ to: anchor(l.paper), w: w(l.sim), kind: 'helps' }))];
  const seen = new Set(), count = {};
  const live = [...rows].sort((a, b) => b.w - a.w)                             // strongest first; at most six of each kind
    .filter(r => r.to !== from && r.to.sx != null && !seen.has(r.kind + r.to.id) && seen.add(r.kind + r.to.id) && (count[r.kind] = (count[r.kind] || 0) + 1) <= 6);
  return { from, rows: live, ids: new Set([from.id, s.id, ...live.map(r => r.to.id)]) };
}

function drawSpotlight(now) {
  const sp = S.spot;
  if (!sp || sp.from.sx == null || S.merge > 0.6) return;
  sp.rows.forEach((r, i) => {
    const a = sp.from, b = r.to, dx = b.sx - a.sx, dy = b.sy - a.sy, cx = (a.sx + b.sx) / 2 - dy * 0.13, cy = (a.sy + b.sy) / 2 + dx * 0.13;
    const ink = r.kind === 'pull' ? WHITE : ACCENT;
    ctx.strokeStyle = css(ink, 0.35 + 0.6 * r.w); ctx.lineWidth = 1 + 2.8 * r.w;
    ctx.setLineDash(r.kind === 'fills' ? [] : r.kind === 'helps' ? [7, 5] : [4, 6]); ctx.lineDashOffset = 0;
    ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.quadraticCurveTo(cx, cy, b.sx, b.sy); ctx.stroke(); ctx.setLineDash([]);
    ctx.lineWidth = 1.3; ctx.strokeStyle = css(ink, 0.5 + 0.45 * r.w);                          // ring around the linked node
    ctx.beginPath(); ctx.arc(b.sx, b.sy, ((b.r || 5) * b.sc / Math.sqrt(Math.max(1, S.zoom))) + 5, 0, 6.2832); ctx.stroke();
    const phase = (now / 12000 + i * 0.29) % 1;                                                // one light per link about every 12 seconds, not all at once
    if (phase < 0.14) {
      const u = phase / 0.14, k = 1 - u;
      ctx.globalCompositeOperation = 'lighter';
      sprite(S.glow, k * k * a.sx + 2 * k * u * cx + u * u * b.sx, k * k * a.sy + 2 * k * u * cy + u * u * b.sy, 6 + 5 * r.w, 0.6 * Math.sin(Math.PI * u));
      ctx.globalCompositeOperation = 'source-over';
    }
  });
}

/* The researchers of a group are shown while the pointer is over the group (its papers, its name, or its
   row in the legend), and for a selected paper or researcher. */
function updateResearchers() {
  const sel = S.selected, k = 1 - Math.exp(-S.dt / 110);
  // two levels of zooming in: first the one-word labels of the papers, then the researchers instead
  S.near = smooth((S.zoom - 1.65) / 0.3);                                    // authors from about 1.65 times zoom, full at 1.95
  S.near1 = smooth((S.zoom - 1.15) / 0.3) * (1 - smooth((S.zoom - 2.6) / 0.5));   // paper labels: full after one wheel step, leaving only from about 2.6 times zoom
  for (const g of S.data.views[S.view].groups) {
    const H = S.nodes.get('g' + g.id), s = S.sec[g.id];
    let on = S.focusGroup === g.id || (S.hover && S.hover === H);
    if (!on && S.ptr && H.sx != null && !(S.drag && S.drag.moved)) on = Math.hypot(S.ptr[0] - H.sx, S.ptr[1] - H.sy) < s.reach * H.sc + 6;
    S.rv[g.id] = (S.rv[g.id] ?? 0) + ((on ? 1 : 0) - (S.rv[g.id] ?? 0)) * k;
  }
  // Details (paper labels, authors) are shown for one group only: the one the pointer is closest to, or the
  // one closest to the middle of the view when the pointer is elsewhere. The other groups stay plain.
  const aim = S.ptr || [S.bx, S.by];
  let pickG = null, best = 1e9;
  for (const g of S.data.views[S.view].groups) {
    const H = S.nodes.get('g' + g.id), d = Math.hypot(aim[0] - H.sx, aim[1] - H.sy) - (S.detG === g.id ? 40 : 0);    // the current group is kept a little longer
    if (H.sx != null && d < best) { best = d; pickG = g.id; }
  }
  S.detG = pickG;
  for (const g of S.data.views[S.view].groups) S.det[g.id] = (S.det[g.id] ?? 0) + ((g.id === pickG ? 1 : 0) - (S.det[g.id] ?? 0)) * k;
  for (const q of S.sats) {
    const own = sel === q.person || sel === q.host || (S.spot && S.spot.ids.has(q.host.id));
    q.show = own ? 1 : Math.max(S.near * (S.det[q.host.group] ?? 0), (1 - S.near1) * smooth(S.rv[q.host.group] ?? 0));   // at the first zoom level the pointer does not bring up researchers
  }
}

function frame(now) {
  S.dt = Math.min(120, now - (S.now || now)); S.now = now;
  if (S.t0 == null) S.t0 = now;
  S.t = S.skip ? 1e4 : (now - S.t0) / 1000;
  fit(); updateZoomer();
  for (const n of S.nodes.values()) {
    if (!n.to) continue;
    const u = smooth((now - n.ts) / 1500);
    n.p = u >= 1 ? n.to : mix(n.from, n.to, u);
  }
  if (S.mode === 'papers') for (const q of S.sats) {                         // the author dots of a clicked paper step outward and make room
    const want = S.selected === q.host ? 1 : 0;
    q.sp = (q.sp ?? 0) + (want - (q.sp ?? 0)) * (1 - Math.exp(-S.dt / 140));
    if (q.sp > 0.003 && q.host.p) q.p = add(q.host.p, mul(sub(q.p, q.host.p), 1 + 1.5 * q.sp));
  }
  if (S.merge > 0) {                                                         // zoomed out: the nodes move into the hub of their group
    for (const n of S.leaves) n.p = mix(n.p, S.nodes.get('g' + n.group).p, S.merge);
    if (S.mode === 'papers') for (const q of S.sats) q.p = mix(q.p, S.nodes.get('g' + q.host.group).p, S.merge);
  }
  for (const n of S.nodes.values()) {
    if (!n.to) continue;
    const pr = project(n.p); n.sx = pr[0]; n.sy = pr[1]; n.sc = pr[2]; n.z = pr[3]; n.fog = fogOf(pr[3]);
  }
  const kv = 1 - Math.exp(-S.dt / 160);
  for (const n of [...S.papers, ...S.persons]) n.vis = (n.vis ?? 1) + ((yearOn(n) ? 1 : 0) - (n.vis ?? 1)) * kv;
  S.spot = spotlight();
  updateResearchers();
  draw();
  requestAnimationFrame(frame);
}

/* ---------- interaction ---------- */
function pick(x, y) {
  let best = null, bz = 1e9;
  const live = new Set([...S.leaves, ...(S.mode === 'papers' ? S.sats : []), ...S.uploads.filter(u => !u.off).map(u => S.nodes.get(u.id))]);
  for (const n of live) {
    if (!(n.pop > 0.5) || n.sx == null || S.off.has((n.host || n).group) || ((n.host || n).vis ?? 1) < 0.5) continue;      // greyed nodes cannot be picked
    const small = n.type === 'sat';
    const r = Math.max((small ? 3 : n.r) * n.sc + 4, small ? 6 : 10);
    if (Math.hypot(n.sx - x, n.sy - y) < r && n.z < bz) { best = n; bz = n.z; }
  }
  if (best) return best;
  const l = S.labelRects.find(r => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1);
  return l ? S.nodes.get('g' + l.g) : null;
}

function showTip(n, sx, sy) {
  const tip = $('tip');
  if (!n) { tip.hidden = true; return; }
  let html = '';
  if (n.type === 'paper') {
    const uni = n.paper.authors.filter(a => a.unilu).map(a => a.name);
    html = esc(n.paper.title) + `<small>${esc((uni.length ? uni : n.paper.authors.slice(0, 3).map(a => a.name)).join(', '))}</small>`;
  } else if (n.type === 'person' || n.type === 'sat') html = esc(n.name) + `<small>${n.papers.length} paper${n.papers.length > 1 ? 's' : ''} in this set</small>`;
  else if (n.type === 'group') { const g = S.data.views[S.view].groups[+n.id.slice(1)]; html = esc(g.name) + `<small>${S.sec[g.id].n} ${S.mode === 'authors' ? 'authors' : 'papers'}</small>`; }
  else if (n.type === 'upload') html = esc(n.upload.file) + '<small>Uploaded paper</small>';
  tip.innerHTML = html; tip.hidden = false;
  tip.style.left = Math.min(sx + 14, S.W - 340) + 'px'; tip.style.top = (sy + 16) + 'px';
}

function memberRows(member) {
  const V = S.data.views[S.view];
  return member.map((w, g) => [w, g]).filter(x => x[0] >= 0.08).sort((a, b) => b[0] - a[0]).map(([w, g]) =>
    `<div class="member"><i style="background:${GROUP_COLORS[g]}"></i><span>${esc(V.groups[g].name)}</span><b>${Math.round(w * 100)}%</b></div>
     <div class="bar" style="width:${Math.max(3, w * 100 * 0.9)}%;background:${GROUP_COLORS[g]}"></div>`).join('');
}

function showPanel(n) {
  const panel = $('panel');
  S.selected = n;
  if (!n) { panel.hidden = true; return; }
  let h = '<button class="close" aria-label="Close">×</button>';
  if (n.type === 'paper') {
    const p = n.paper;
    h += `<h2>${esc(p.title)}</h2><p class="muted">${p.authors.map(a => a.unilu ? `<a data-go="a:${esc(a.name)}"><b>${esc(a.name)}</b></a>` : esc(a.name)).slice(0, 12).join(', ')}${p.authors.length > 12 ? ' and ' + (p.authors.length - 12) + ' more' : ''}</p>`;
    h += `<h3>Groups</h3>${memberRows(n.member)}`;
    const pct = x => Math.round(x.sim * 100), other = id => S.nodes.get(id).paper.title;
    if (p.fills && p.fills.length) {
      h += `<h3>Papers that have something close to what this paper lacks</h3><ul>${p.fills.map(l => `<li>${esc(l.theirs)} <span class="muted">— <a data-go="${l.paper}">${esc(other(l.paper))}</a> · ${pct(l)}%</span></li>`).join('')}</ul>`;
      h += `<h3>Papers that lack something close to what this paper has</h3><ul>${p.helps.map(l => `<li>${esc(l.theirs)} <span class="muted">— <a data-go="${l.paper}">${esc(other(l.paper))}</a> · ${pct(l)}%</span></li>`).join('')}</ul>`;
      h += '<p class="note">These links are drawn on the tree: solid for the first list, dashed for the second. They come from the closeness of wording between the lists of the two papers. The percentage is that closeness. None has been judged.</p>';
    }
    h += `<h3>Field</h3><p>${esc(p.field)}</p><h3>Summary</h3><p>${esc(p.summary)}</p>`;
    if (p.source === 'abstract') h += '<p class="note">The full text of this paper was not available. Its lists come from the title and the abstract only.</p>';
    h += `<h3>Lacks (${p.lacks.length})</h3><ul>${p.lacks.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
    h += `<h3>Has (${p.has.length})</h3><ul>${p.has.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
  } else if (n.type === 'upload') {
    const u = n.upload, r = u.result;
    h += `<h2>${esc(u.file)}</h2>`;
    if (r) h += '<button class="save-pdf" title="Opens the print window of the browser. Choose Save as PDF there.">Save as PDF</button>';
    if (!r) h += '<p class="muted">Reading the paper …</p>';
    else {
      const v = r.views[S.view];
      h += `<p class="muted">${esc(r.title_guess)}</p><h3>Placed in</h3>${memberRows(v.member)}`;
      if (r.profile) {
        const pc = x => Math.round(x.sim * 100), ttl = id => S.nodes.get(id).paper.title;
        h += `<h3>Summary</h3><p>${esc(r.profile.summary)}</p>`;
        h += `<h3>Papers that have something close to what your paper lacks</h3><ul>${r.fills.map(l => `<li><b>You lack:</b> ${esc(l.mine)}<br><b>They have:</b> ${esc(l.theirs)} <span class="muted">— <a data-go="${esc(l.paper)}">${esc(ttl(l.paper))}</a> · ${pc(l)}%</span></li>`).join('')}</ul>`;
        h += `<h3>Papers that lack something close to what your paper has</h3><ul>${r.helps.map(l => `<li><b>You have:</b> ${esc(l.mine)}<br><b>They lack:</b> ${esc(l.theirs)} <span class="muted">— <a data-go="${esc(l.paper)}">${esc(ttl(l.paper))}</a> · ${pc(l)}%</span></li>`).join('')}</ul>`;
        h += `<h3>What your paper lacks (${r.profile.lacks.length})</h3><ul>${r.profile.lacks.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
        h += `<h3>What your paper has (${r.profile.has.length})</h3><ul>${r.profile.has.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
        h += '<p class="note">A language model read your paper and wrote the two lists. The links to other papers come from the closeness of wording between the lists (the percentage); they are drawn on the tree, solid for the first list and dashed for the second. No link has been judged.</p>';
        panel.innerHTML = h; panel.hidden = false; panel.scrollTop = 0;
        return;
      }
      h += `<h3>Pulled toward</h3><ul>${v.neighbours.map(x => `<li><a data-go="${x.paper}">${esc(S.nodes.get(x.paper).paper.title)}</a> <span class="muted">${Math.round(x.weight * 100)}%</span></li>`).join('')}</ul>`;
      h += `<h3>Needs of other papers closest to this text</h3><ul>${r.closest.lacks.map(x => `<li>${esc(x.text)} <span class="muted">— <a data-go="${x.paper}">${esc(x.title)}</a></span></li>`).join('')}</ul>`;
      h += `<h3>Assets of other papers closest to this text</h3><ul>${r.closest.has.map(x => `<li>${esc(x.text)} <span class="muted">— <a data-go="${x.paper}">${esc(x.title)}</a></span></li>`).join('')}</ul>`;
      const against = { lacks: 'with what each analysed paper lacks', has: 'with what each analysed paper has', all: 'with the full text of each analysed paper' }[S.view];
      h += `<p class="note">This paper has no profile of needs and assets. In this view its text is compared ${against}, and it is pulled toward the six closest papers. The lists show what is closest in wording; nothing here has been judged.</p>`;
    }
  } else if (n.type === 'person') {
    h += `<h2>${esc(n.name)}</h2><p class="muted">${n.papers.length} paper${n.papers.length > 1 ? 's' : ''} in this set</p><h3>Groups</h3>${memberRows(n.member)}`;
    h += `<h3>Papers in this set</h3><ul>${n.papers.map(id => `<li><a data-go="${id}">${esc(S.nodes.get(id).paper.title)}</a></li>`).join('')}</ul>`;
    if (n.papers.length > 1) h += '<p class="note">The shares are the mean over this author\'s papers.</p>';
  } else if (n.type === 'group') {
    const g = S.data.views[S.view].groups[+n.id.slice(1)], authors = S.mode === 'authors';
    const ps = S.leaves.filter(p => p.group === g.id).sort((a, b) => b.m - a.m);
    h += `<h2>${esc(g.name)}</h2><p class="muted">${ps.length} ${authors ? 'authors' : 'papers'}, the strongest members first</p>`;
    h += `<p class="muted">${(g.words || []).map(w => esc(w[0])).join(' · ')}</p>`;
    h += `<ul>${ps.map(p => `<li><a data-go="${esc(p.id)}">${esc(authors ? p.name : p.paper.title)}</a> <span class="muted">${Math.round(p.m * 100)}%</span></li>`).join('')}</ul>`;
    h += `<p class="note">The percentage is the share of the ${authors ? 'author' : 'paper'} that belongs to this group. It compares the ${authors ? "author's papers" : 'paper'} with the middle of each of the eight groups; the eight shares add up to 100%. A low value means the ${authors ? 'author' : 'paper'} also sits close to other groups.</p>`;
  }
  panel.innerHTML = h; panel.hidden = false; panel.scrollTop = 0;
}

/* Legend, bottom left. Three rows: the groups (click a name to switch the group off or on), the
   publication years (same), and what the lines mean. */
function renderLegend() {
  const V = S.data.views[S.view], authors = S.mode === 'authors', node = authors ? 'author' : 'paper';
  const line = (dash, w, col) => `<svg width="26" height="10" aria-hidden="true"><line x1="1" y1="5" x2="25" y2="5" stroke="${col || '#ecf1ff'}" stroke-width="${w}" ${dash ? `stroke-dasharray="${dash}"` : ''}/></svg>`;
  const keys = [
    [line('', 2.4), `Belongs to the group. Thicker and shorter: the ${node} belongs more strongly.`, 'Member of group'],
    [line('1 4', 1.4, '#9db4e8'), `Shown for a clicked ${node}: it also belongs to a second group, with a share of at least 25%. The colour is that of the second group.`, 'Clicked: also in a second group'],
  ];
  if (!authors) keys.push([line('', 1) + '<i class="dot"></i>', 'A researcher of the university who is an author of the paper. Shown over a group or when zoomed in.', 'Researcher']);
  keys.push([line('4 4', 1.4), 'An uploaded paper is pulled toward the six papers whose text is closest to it. Thicker: closer.', 'Uploaded paper']);
  keys.push([line('', 2, '#7db4ff'), `Shown for a clicked ${node}: the ${node}s that have something close to what it lacks.`, 'Clicked: has what it lacks']);
  keys.push([line('5 4', 2, '#7db4ff'), `Shown for a clicked ${node}: the ${node}s that lack something close to what it has.`, 'Clicked: lacks what it has']);
  keys.push(['', 'Double-click a group name or a paper to rename it. The new name is kept in this browser. An empty name brings the original back.', 'Double-click a label to rename']);
  keys.push(['<i class="size s"></i><i class="size l"></i>', `Node size: how strongly the ${node} belongs to its group.`, 'Strength of membership']);
  const years = [...new Set(S.papers.map(n => n.paper.year).filter(y => y != null))].sort();
  const shown = S.papers.filter(n => !S.off.has(n.group) && yearOn(n)).length, filtered = S.off.size || S.yearsOff.size;
  $('count').textContent = (filtered ? shown + ' / ' : '') + S.papers.length + ' papers';
  const ups = S.uploads.length ? `<div class="lrow"><span class="lab">Yours</span><div class="items">` + S.uploads.map(u =>
    `<span class="up"><button class="upl${u.off ? ' off' : ''}" data-u="${u.id}" aria-pressed="${!u.off}" title="Click to ${u.off ? 'show' : 'hide'} this paper">${esc(u.file)}</button><button class="del" data-del="${u.id}" title="Remove this paper" aria-label="Remove ${esc(u.file)}">×</button></span>`).join('') + `</div></div>` : '';
  $('legend').innerHTML = ups +
    `<div class="lrow"><span class="lab">Groups</span><div class="items">` + V.groups.map(g =>
      `<button class="row${S.off.has(g.id) ? ' off' : ''}" data-g="${g.id}" aria-pressed="${!S.off.has(g.id)}" title="Click to switch this group ${S.off.has(g.id) ? 'on' : 'off'}"><i style="--c:${GROUP_COLORS[g.id]}"></i>${esc(g.name)}<span class="n">${S.sec[g.id].n}</span></button>`).join('') +
    `</div></div><div class="lrow"><span class="lab">Year</span><div class="items">` + years.map(y =>
      `<button class="yr${S.yearsOff.has(y) ? ' off' : ''}" data-y="${y}" aria-pressed="${!S.yearsOff.has(y)}" title="Click to switch papers of ${y} ${S.yearsOff.has(y) ? 'on' : 'off'}">${y}<span class="n">${S.papers.filter(n => n.paper.year === y).length}</span></button>`).join('') +
      (filtered ? '<button class="reset" data-reset="1">Show all</button>' : '') +
    `</div></div><div class="lrow"><span class="lab">Lines</span><div class="items">` + keys.map(k => `<span class="key" role="button" tabindex="0" data-info="${esc(k[1])}">${k[0]}${k[2]}</span>`).join('') +
    `</div></div>`;
}

function setView(v) {
  S.view = v;
  document.querySelectorAll('.tabs button').forEach(b => { b.classList.toggle('on', b.dataset.view === v); b.setAttribute('aria-selected', b.dataset.view === v); });
  S.off.clear();                                                             // the groups differ from view to view
  layout(); renderLegend();
  if (S.selected) showPanel(S.selected.type === 'group' ? null : S.selected);
}
function setMode(m) {
  S.mode = m; S.skip = true;
  document.querySelectorAll('.mode button').forEach(b => { b.classList.toggle('on', b.dataset.mode === m); b.setAttribute('aria-pressed', b.dataset.mode === m); });
  layout(); renderLegend(); buildZoomer();
  if (S.selected && S.selected.type === 'group') showPanel(S.selected);
}

/* ---------- zoom control ---------- */
/* The control at the left shows the level of detail and sets it: drag the handle, click a level to go straight
   to it, or step with + and −. A level is [place on the track (0 bottom, 1 top), zoom, name, what it shows]. */
const LEVELS = {
  papers: [[0, 0.5, 'Groups', 'Each group as one cloud with its name'], [0.27, 1, 'Tree', 'Every paper as a node'],
    [0.52, 1.5, 'Papers', 'One word for each paper of the group in view'], [0.78, 2.15, 'Authors', 'The authors of the papers of the group in view']],
  authors: [[0, 0.5, 'Groups', 'Each group as one cloud with its name'], [0.3, 1, 'Tree', 'Every author as a node, with as many names as fit'], [0.65, 1.8, 'Names', 'Closer: room for more names']],
};
const zPts = () => [...LEVELS[S.mode].map(l => [l[0], Math.log(l[1])]), [1, Math.log(4)]];
function zoomAt(pos) {                                                       // place on the track -> zoom
  const P = zPts(); pos = clamp(pos);
  for (let i = 1; i < P.length; i++) if (pos <= P[i][0]) return Math.exp(P[i - 1][1] + (P[i][1] - P[i - 1][1]) * (pos - P[i - 1][0]) / (P[i][0] - P[i - 1][0]));
  return 4;
}
function posOf(z) {                                                          // zoom -> place on the track
  const P = zPts(), l = Math.log(clamp(z, 0.5, 4));
  for (let i = 1; i < P.length; i++) if (l <= P[i][1]) return P[i - 1][0] + (P[i][0] - P[i - 1][0]) * (l - P[i - 1][1]) / (P[i][1] - P[i - 1][1]);
  return 1;
}
function setZoom(z) {                                                        // around the clicked node if it is in view, else around the middle
  const n = S.selected, a = S.area, seen = n && n.type !== 'group' && n.sx != null && n.sx > 0 && n.sx < a[2] && n.sy > 52 && n.sy < a[3];
  S.skip = true; S.zt = clamp(z, 0.5, 4); S.za = seen ? [n.sx, n.sy] : [S.bx, S.by];
}
function buildZoomer() {
  document.querySelector('#zoomer .zstops').innerHTML = LEVELS[S.mode].map(l => `<button style="bottom:${l[0] * 100}%" data-z="${l[1]}" title="${l[3]}">${l[2]}</button>`).join('');
  buildZoomer.last = null;
}
function updateZoomer() {
  const z = $('zoomer'), pos = posOf(S.zoom), L = LEVELS[S.mode], tp = posOf(S.zt);
  let on = 0; L.forEach((l, i) => { if (Math.abs(l[0] - tp) < Math.abs(L[on][0] - tp)) on = i; });
  const key = [Math.round(pos * 500), on, Math.round(S.midY)].join();
  if (key === buildZoomer.last) return;
  buildZoomer.last = key;
  z.style.top = Math.round(S.midY) + 'px';
  z.querySelector('.zhandle').style.bottom = z.querySelector('.zfill').style.height = (pos * 100).toFixed(1) + '%';
  z.querySelectorAll('.zstops button').forEach((b, i) => b.classList.toggle('on', i === on));
}
{
  const z = $('zoomer'), track = z.querySelector('.ztrack');
  const at = e => { const r = track.getBoundingClientRect(); setZoom(zoomAt((r.bottom - e.clientY) / r.height)); };
  track.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; track.setPointerCapture(e.pointerId); z.classList.add('held'); at(e); });
  track.addEventListener('pointermove', e => { if (track.hasPointerCapture(e.pointerId)) at(e); });
  track.addEventListener('pointerup', () => z.classList.remove('held'));
  z.addEventListener('wheel', e => { e.preventDefault(); setZoom(S.zt * Math.exp(-(e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY) * 0.0042)); }, { passive: false });
  z.addEventListener('click', e => {
    const stop = e.target.closest('.zstops button'), step = e.target.closest('.zstep');
    if (stop) return setZoom(+stop.dataset.z);
    if (!step) return;
    const zs = LEVELS[S.mode].map(l => l[1]), up = +step.dataset.step > 0;       // one level closer or back; above the last level, in plain steps
    const next = up ? zs.find(v => v > S.zt + 0.02) : [...zs].reverse().find(v => v < S.zt - 0.02);
    setZoom(next ?? (up ? S.zt * 1.35 : 0.5));
  });
}

/* ---------- save as PDF ---------- */
/* The details of an uploaded paper (side panel) are saved through the print window of the browser, where
   "Save as PDF" is chosen. While printing, the page shows only that part, in dark text on white (see the print
   rules in style.css). */
function savePdf(part, title) {
  const old = document.title, cls = 'print-' + part;
  const done = () => { document.body.classList.remove(cls); document.title = old; window.removeEventListener('afterprint', done); };
  document.body.classList.add(cls); document.title = 'MissingLink - ' + title.replace(/\.[a-z]{2,4}$/i, '');     // the proposed file name
  window.addEventListener('afterprint', done);
  window.print();
}
/* ---------- start again ---------- */
/* A click on the name MissingLink (or Shift+R) gives a clean beginning: no uploads, no filters, the original
   labels, the first view, and the opening from the start. */
function startAgain() {
  try { for (const k of Object.keys(localStorage)) if (k.startsWith('missinglink-labels:')) localStorage.removeItem(k); } catch (e) { /* nothing stored */ }
  location.assign('/');
}
document.querySelector('.brand').addEventListener('click', e => { if (e.target.id !== 'count') startAgain(); });
window.addEventListener('keydown', e => {
  if (e.key === 'R' && e.shiftKey && !e.metaKey && !e.ctrlKey && !e.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) startAgain();
});

/* ---------- help ---------- */
$('help-btn').addEventListener('click', () => { $('help').hidden = !$('help').hidden; });
$('help').addEventListener('click', e => { if (e.target === $('help') || e.target.classList.contains('help-close')) $('help').hidden = true; });

/* Renamed labels are kept in this browser, per set of papers. An empty name brings the original back. */
const labelKey = () => 'missinglink-labels:' + S.papers.length + ':' + S.papers[0].id;
function applyLabels() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(labelKey()) || '{}'); } catch (e) { /* no stored labels */ }
  for (const [v, V] of Object.entries(S.data.views)) for (const g of V.groups) { g.name0 = g.name0 ?? g.name; g.name = saved['g|' + v + '|' + g.id] || g.name0; }
  for (const n of S.papers) { n.label0 = n.label0 ?? n.label; n.label = saved['p|' + n.id] || n.label0; }
  S.clouds = {}; S.saved = saved;
}
function rename(n, x, y) {
  const box = $('rename'), isGroup = n.type === 'group', g = isGroup ? S.data.views[S.view].groups[+n.id.slice(1)] : null;
  const key = isGroup ? 'g|' + S.view + '|' + g.id : 'p|' + n.id;
  box.value = isGroup ? g.name : n.label; box.hidden = false;
  box.style.left = clamp(x - 110, 8, S.W - 240) + 'px'; box.style.top = clamp(y - 16, 60, S.H - 60) + 'px';
  box.focus(); box.select();
  const done = save => {
    box.hidden = true; box.onkeydown = box.onblur = null;
    if (!save) return;
    const v = box.value.trim();
    if (v) S.saved[key] = v.slice(0, 60); else delete S.saved[key];
    try { localStorage.setItem(labelKey(), JSON.stringify(S.saved)); } catch (e) { /* storage not available */ }
    applyLabels(); renderLegend();
    if (S.selected) showPanel(S.selected);
  };
  box.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') done(true); else if (e.key === 'Escape') done(false); };
  box.onblur = () => done(true);
}

function toast(msg) {
  const t = $('toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.h); toast.h = setTimeout(() => { t.hidden = true; }, 5000);
}

/* ---------- waiting for the model: an estimate of the progress ---------- */
/* The model reports no progress, so the percentage is an estimate from the time passed and the time such a step
   took in this browser before. It reaches 90% at the expected time and then slows down; it never shows 100%
   before the result is there. */
const WAIT = { upload: 35 };                                                  // seconds, until this browser has its own figures
const expected = kind => { try { return +localStorage.getItem('missinglink-wait:' + kind) || WAIT[kind] || 30; } catch (e) { return WAIT[kind] || 30; } };
const waitShare = window.waitShare = (kind, t0) => Math.min(0.98, 1 - Math.exp(-2.3 * (performance.now() - t0) / 1000 / expected(kind)));
const waitDone = window.waitDone = (kind, t0) => {
  try { localStorage.setItem('missinglink-wait:' + kind, (0.5 * expected(kind) + 0.5 * (performance.now() - t0) / 1000).toFixed(1)); } catch (e) { /* not kept */ }
};

/* ---------- upload ---------- */
async function upload(file) {
  S.skip = true;
  const id = 'u' + (S.nextUpload = (S.nextUpload || 0) + 1);
  const u = { id, file: file.name, result: null, state: 'reading', wait: 'upload', tF: performance.now(), frags: [] };
  node(id, 'upload', { upload: u, pop: 0, r: 7 });
  S.uploads.push(u);
  try {
    const res = await fetch('/api/upload', { method: 'POST', headers: { 'X-Filename': encodeURIComponent(file.name) }, body: file });
    const json = await res.json();
    if (!res.ok) throw new Error(json.error || 'The upload failed.');
    waitDone('upload', u.tF);
    u.result = json;
    u.frags = [json.title_guess, ...(json.snippets || [])].filter(Boolean).map(s => clip(s, 56));
    layout();
    const n = S.nodes.get(id); n.from = n.p = n.to;
    if (S.zt < 1) S.zt = 1;                                                  // show the nodes while the paper is drawn in
    u.state = 'floating';                                                    // it is drawn in from where it floats
    renderLegend();
    showPanel(n);
  } catch (e) {
    S.uploads = S.uploads.filter(q => q !== u); S.nodes.delete(id);
    toast(e.message);
  }
}
const uploadAll = files => [...files].reduce((p, f) => p.then(() => upload(f)), Promise.resolve());

/* ---------- events ---------- */
function resize() {
  const dpr = window.devicePixelRatio || 1;
  S.W = window.innerWidth; S.H = window.innerHeight;
  canvas.width = S.W * dpr; canvas.height = S.H * dpr;
}
canvas.addEventListener('pointerdown', e => {
  S.drag = { x: e.clientX, y: e.clientY, moved: false };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener('pointermove', e => {
  S.mouse = [clamp(e.clientX / S.W * 2 - 1, -1, 1), clamp(e.clientY / S.H * 2 - 1, -1, 1)];
  S.ptr = [e.clientX, e.clientY];
  if (S.drag) {
    const dx = e.clientX - S.drag.x, dy = e.clientY - S.drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) { S.drag.moved = true; canvas.classList.add('dragging'); }
    if (S.drag.moved) { S.pan[0] += dx; S.pan[1] += dy; S.drag.x = e.clientX; S.drag.y = e.clientY; }
    return;
  }
  const n = pick(e.clientX, e.clientY);
  S.hover = n; canvas.classList.toggle('pointing', !!n); showTip(n, e.clientX, e.clientY);
});
canvas.addEventListener('pointerup', e => {
  const d = S.drag; S.drag = null; canvas.classList.remove('dragging');
  if (!d || d.moved) return;
  if (!S.skip && S.t < S.T.end) { S.skip = true; return; }                    // a click during the opening shows the full tree
  const n = pick(e.clientX, e.clientY);
  if (n && S.selected === (n.type === 'sat' ? n.person : n)) return showPanel(null);     // a second click on the selected node lets it go
  showPanel(n && n.type === 'sat' ? n.person : n);
});
canvas.addEventListener('pointerleave', () => { S.hover = null; S.ptr = null; S.mouse = [0, 0]; showTip(null); });
canvas.addEventListener('wheel', e => {
  e.preventDefault();
  const step = e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY;                  // lines or pixels
  S.zt = clamp(S.zt * Math.exp(-step * (e.ctrlKey ? 0.012 : 0.0042)), 0.5, 4);   // a pinch on the trackpad arrives with ctrlKey
  S.za = [e.clientX, e.clientY];
}, { passive: false });
canvas.addEventListener('dblclick', e => {                                   // on a group name or a paper: rename it; elsewhere: back to the normal view
  const n = pick(e.clientX, e.clientY);
  if (n && (n.type === 'group' || (n.type === 'paper' && S.mode === 'papers'))) return rename(n, e.clientX, e.clientY);
  S.zt = 1; S.pan = [0, 0]; S.za = [S.bx, S.by];
});

document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
document.querySelectorAll('.mode button').forEach(b => b.addEventListener('click', () => setMode(b.dataset.mode)));
$('upload-btn').addEventListener('click', () => $('file').click());
$('file').addEventListener('change', e => { uploadAll(e.target.files); e.target.value = ''; });
$('panel').addEventListener('click', e => {
  if (e.target.classList.contains('close')) return showPanel(null);
  if (e.target.classList.contains('save-pdf')) return savePdf('panel', S.selected && S.selected.upload ? S.selected.upload.file : 'paper');
  const a = e.target.closest('[data-go]'); if (a) showPanel(S.nodes.get(a.dataset.go));
});
$('legend').addEventListener('mouseover', e => { const r = e.target.closest('.row'); S.focusGroup = r && !S.off.has(+r.dataset.g) ? +r.dataset.g : null; });   // a group that is switched off is not highlighted
$('legend').addEventListener('mouseleave', () => { S.focusGroup = null; });
/* A click on an entry of the Lines row shows its explanation just above it; a click anywhere else closes it. */
function explain(key) {
  const tip = $('tip');
  if (!key || tip.dataset.for === key.dataset.info && !tip.hidden) { tip.hidden = true; tip.dataset.for = ''; return; }
  tip.textContent = key.dataset.info; tip.dataset.for = key.dataset.info; tip.hidden = false;
  const r = key.getBoundingClientRect();
  tip.style.left = clamp(r.left, 8, S.W - 336) + 'px'; tip.style.top = (r.top - tip.offsetHeight - 8) + 'px';
}
document.addEventListener('click', e => { if (!e.target.closest('.key')) explain(null); });
$('legend').addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.classList.contains('key')) { e.preventDefault(); e.stopPropagation(); explain(e.target); } });

$('legend').addEventListener('click', e => {
  const toggle = (set, v) => { if (set.has(v)) set.delete(v); else set.add(v); };
  const key = e.target.closest('.key');
  if (key) return explain(key);
  const r = e.target.closest('.row'), y = e.target.closest('.yr'), up = e.target.closest('.upl'), del = e.target.closest('.del');
  if (up || del) {                                                           // an uploaded paper: hide or show it, or remove it
    const u = S.uploads.find(q => q.id === (up ? up.dataset.u : del.dataset.del));
    if (!u) return;
    if (up) u.off = !u.off;
    else { S.uploads = S.uploads.filter(q => q !== u); S.nodes.delete(u.id); }
    if (S.selected && S.selected.id === u.id && (del || u.off)) showPanel(null);
    layout(); renderLegend(); return;
  }
  if (r) toggle(S.off, +r.dataset.g);
  else if (y) toggle(S.yearsOff, +y.dataset.y);
  else if (e.target.closest('.reset')) { S.off.clear(); S.yearsOff.clear(); }
  else return;
  S.focusGroup = null; renderLegend();
});
window.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('help').hidden) $('help').hidden = true; else if (e.key === 'Escape') showPanel(null); else if (e.key === ' ' || e.key === 'Enter') S.skip = true; });
window.addEventListener('resize', resize);
window.addEventListener('dragover', e => { e.preventDefault(); $('drop').hidden = false; });
window.addEventListener('dragleave', e => { if (!e.relatedTarget) $('drop').hidden = true; });
window.addEventListener('drop', e => { e.preventDefault(); $('drop').hidden = true; if (e.dataTransfer.files.length) uploadAll(e.dataTransfer.files); });

/* ---------- start ---------- */
fetch('/data/tree.json').then(r => r.json()).then(data => {
  S.data = data; resize();
  S.sprites = GC.map(c => blob(soft(c), [[0, 0.5], [0.2, 0.36], [0.45, 0.17], [0.7, 0.06], [1, 0]]));
  S.glow = blob(WHITE, [[0, 1], [0.2, 0.55], [0.5, 0.14], [1, 0]]);
  S.cam = { cy: 1, sy: 0, cp: 1, sp: 0 };
  S.now = performance.now();
  S.bx = S.W / 2; S.by = 52 + (S.H - 52) / 2; S.za = [S.bx, S.by];
  initNodes(); shortLabels(); applyLabels(); buildIntro(); layout(); renderLegend(); buildZoomer();
  for (let i = 0; i < 80; i++) fit();                                        // settle the view before the first frame
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) S.skip = true;
  const start = () => requestAnimationFrame(frame);                           // the opening starts when the page is first seen
  if (document.hidden) document.addEventListener('visibilitychange', start, { once: true }); else start();
});
