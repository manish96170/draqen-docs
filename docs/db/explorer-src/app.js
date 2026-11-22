(function () {
'use strict';
var D = JSON.parse(document.getElementById('data').textContent);
var $ = function (s, r) { return (r || document).querySelector(s); };
var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
function hi(s, q) {
  s = String(s); if (!q) return esc(s);
  var i = s.toLowerCase().indexOf(q.toLowerCase()); if (i < 0) return esc(s);
  return esc(s.slice(0, i)) + '<mark>' + esc(s.slice(i, i + q.length)) + '</mark>' + esc(s.slice(i + q.length));
}

/* ------------------------------------------------------------------ data model */
var DOM = D.domains, T = D.tables, NT = T.length;
var TI = {}; T.forEach(function (t, i) { TI[t.n] = i; });
var EG = [];
D.edges.forEach(function (e) {
  var a = TI[e.a], b = TI[e.b]; if (a === undefined || b === undefined) return;
  var cls = e.k === 'polymorphic' ? 'poly' : (e.i || e.s === 'erd') ? 'inf' : e.k === 'tenant' ? 'tenant' : 'fk';
  EG.push({ a: a, b: b, cls: cls, e: e, curv: 0 });
});
EG.forEach(function (g, i) { g.id = i; });
var OUT = T.map(function () { return []; }), INN = T.map(function () { return []; });
EG.forEach(function (g, i) { OUT[g.a].push(i); INN[g.b].push(i); });
var DEG = T.map(function (t, i) { return OUT[i].length + INN[i].length; });
var NB = T.map(function () { return new Set(); });
EG.forEach(function (g) { if (g.a !== g.b) { NB[g.a].add(g.b); NB[g.b].add(g.a); } });
(function () { var pairs = {}; EG.forEach(function (g, i) { var k = Math.min(g.a, g.b) + '_' + Math.max(g.a, g.b); (pairs[k] = pairs[k] || []).push(i); });
  Object.keys(pairs).forEach(function (k) { var l = pairs[k]; l.forEach(function (ei, j) { EG[ei].curv = (j - (l.length - 1) / 2) * 16 * (EG[ei].a > EG[ei].b ? -1 : 1); }); }); })();
var HUBS = new Set(); T.forEach(function (t, i) { if (INN[i].length >= 40 || t.n === 'users' || t.n === 'workspace_members') HUBS.add(i); });
var TAGS = [
  ['tenant', 'tenant-scoped', function (t) { return t.s === 'tenant'; }],
  ['global', 'global', function (t) { return t.s === 'global'; }],
  ['instance-level', 'instance-level', function (t) { return t.s === 'instance' || t.g.indexOf('instance-level') >= 0; }],
  ['system', 'system-only', function (t) { return t.s === 'system' || t.g.indexOf('system') >= 0; }],
  ['audit', 'audit', function (t) { return t.g.indexOf('audit') >= 0; }],
  ['append-only', 'append-only', function (t) { return t.g.indexOf('append-only') >= 0; }],
  ['partitioned', 'partitioned', function (t) { return t.g.indexOf('partitioned') >= 0; }],
  ['ephemeral', 'ephemeral (UNLOGGED)', function (t) { return t.g.indexOf('ephemeral') >= 0; }],
  ['ref-only', 'reference-only', function (t) { return !!t.ro; }],
  ['tier-launch', 'tier: launch', function (t) { return t.tr === 'launch'; }],
  ['tier-ga', 'tier: GA', function (t) { return t.tr === 'GA'; }],
  ['tier-later', 'tier: later', function (t) { return t.tr === 'later'; }]
];
function tableDeg(i) { return DEG[i]; }

/* ------------------------------------------------------------------ state */
var S = { view: 'graph', sel: null, hover: null, q: '', dom: new Set(DOM.map(function (_, i) { return i; })), tags: new Set(), facet: null,
  hood: 0, labels: false, hideHubs: false, kinds: { fk: true, tenant: true, poly: false, inf: false }, path: null, from: '', to: '', ignoreDir: true,
  pathInf: true, pathPoly: false, theme: 'light' };
var COL = {}; function readColors() { var cs = getComputedStyle(document.documentElement); ['--edge', '--edge-tenant', '--edge-poly', '--edge-inf', '--label', '--label-halo', '--canvas', '--accent', '--panel', '--border', '--muted', '--text'].forEach(function (k) { COL[k] = cs.getPropertyValue(k).trim(); }); }

/* ------------------------------------------------------------------ layout */
var N = T.map(function (t, i) { return { i: i, x: 0, y: 0, vx: 0, vy: 0, r: Math.max(4, Math.min(16, 3.5 + Math.sqrt(DEG[i]) * 1.7)), pin: false }; });
function rnd(seed) { var s = seed >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function layout(iters, keepPos) {
  var R = rnd(7), nd = DOM.length, cx = [], cy = [], rad = 560;
  for (var d = 0; d < nd; d++) { var an = (d / nd) * Math.PI * 2 - Math.PI / 2; cx[d] = Math.cos(an) * rad; cy[d] = Math.sin(an) * rad * 0.78; }
  if (!keepPos) N.forEach(function (n, i) { var d = T[i].d; n.x = cx[d] + (R() - .5) * 240; n.y = cy[d] + (R() - .5) * 240; n.vx = n.vy = 0; });
  for (var it = 0; it < iters; it++) {
    var alpha = 1 - it / iters; alpha = Math.max(0.04, alpha * alpha);
    for (var i = 0; i < NT; i++) { var a = N[i];
      for (var j = i + 1; j < NT; j++) { var b = N[j]; var dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy;
        if (d2 > 90000) continue; if (d2 < 1) { dx = R() - .5; dy = R() - .5; d2 = 1; }
        var f = 1500 / (d2 + 40) * alpha, ds = Math.sqrt(d2); var fx = dx / ds * f, fy = dy / ds * f;
        a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy; } }
    for (var e = 0; e < EG.length; e++) { var g = EG[e]; if (g.a === g.b) continue; var p = N[g.a], q = N[g.b];
      var dx2 = q.x - p.x, dy2 = q.y - p.y, dist = Math.sqrt(dx2 * dx2 + dy2 * dy2) || 1;
      var hub = (HUBS.has(g.a) || HUBS.has(g.b)); var same = T[g.a].d === T[g.b].d; var L = hub ? 130 : (same ? 36 : 90);
      var k = hub ? 0.004 : (g.cls === 'fk' || g.cls === 'tenant') ? 0.05 : g.cls === 'inf' ? 0.012 : 0.006;
      var ff = (dist - L) * k * alpha * 1.4; var ux = dx2 / dist * ff, uy = dy2 / dist * ff;
      p.vx += ux; p.vy += uy; q.vx -= ux; q.vy -= uy; }
    for (var m = 0; m < NT; m++) { var n = N[m]; var dd = T[m].d;
      n.vx += (cx[dd] - n.x) * 0.03 * alpha; n.vy += (cy[dd] - n.y) * 0.03 * alpha;
      n.vx -= n.x * 0.0025 * alpha; n.vy -= n.y * 0.0025 * alpha;
      if (!n.pin) { n.vx *= 0.8; n.vy *= 0.8; var sp = Math.sqrt(n.vx * n.vx + n.vy * n.vy); if (sp > 30) { n.vx = n.vx / sp * 30; n.vy = n.vy / sp * 30; } n.x += n.vx; n.y += n.vy; } else { n.vx = n.vy = 0; } }
  }
}

/* ------------------------------------------------------------------ domain scene */
var DN = DOM.map(function (d, i) { var n = T.filter(function (t) { return t.d === i; }).length; var an = (i / DOM.length) * Math.PI * 2 - Math.PI / 2;
  return { i: i, x: Math.cos(an) * 360, y: Math.sin(an) * 280, r: 22 + Math.sqrt(n) * 4.2, n: n, pin: false }; });
var DE = (function () { var m = {}, self = {}; EG.forEach(function (g) { if (g.cls === 'inf' || g.cls === 'poly') return; var a = T[g.a].d, b = T[g.b].d; if (a === b) { self[a] = (self[a] || 0) + 1; return; } var k = a + '>' + b; m[k] = (m[k] || 0) + 1; });
  DN.forEach(function (n) { n.internal = self[n.i] || 0; });
  return Object.keys(m).map(function (k) { var p = k.split('>'); var rev = m[p[1] + '>' + p[0]] ? 1 : 0; return { a: +p[0], b: +p[1], c: m[k], curv: rev ? 22 : 0 }; }); })();

/* ------------------------------------------------------------------ canvas */
var cv = $('#cv'), ctx = cv.getContext('2d'), mini = $('#mini'), mctx = mini.getContext('2d');
var V = { k: 0.6, x: 0, y: 0 }, W = 800, H = 600, DPR = window.devicePixelRatio || 1, dirty = true;
function resize() { var r = cv.getBoundingClientRect(); W = Math.max(50, r.width); H = Math.max(50, r.height); DPR = window.devicePixelRatio || 1; cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
  var mr = mini.getBoundingClientRect(); mini.width = Math.round(mr.width * DPR); mini.height = Math.round(mr.height * DPR); dirty = true; }
function w2s(x, y) { return [x * V.k + V.x, y * V.k + V.y]; }
function s2w(x, y) { return [(x - V.x) / V.k, (y - V.y) / V.k]; }
function sceneNodes() { return S.view === 'domains' ? DN : N; }
function bboxOf(list) { var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; list.forEach(function (n) { x0 = Math.min(x0, n.x - n.r); y0 = Math.min(y0, n.y - n.r); x1 = Math.max(x1, n.x + n.r); y1 = Math.max(y1, n.y + n.r); }); return [x0, y0, x1, y1]; }
function fit(list, pad, left) {
  list = (list && list.length) ? list : sceneNodes(); var b = bboxOf(list); pad = pad === undefined ? 50 : pad; left = left || 0;
  var bw = Math.max(40, b[2] - b[0]), bh = Math.max(40, b[3] - b[1]), aw = Math.max(200, W - left);
  var k = Math.min((aw - pad * 2) / bw, (H - pad * 2) / bh); k = Math.max(0.05, Math.min(1.7, k));
  V.k = k; V.x = left + aw / 2 - (b[0] + bw / 2) * k; V.y = H / 2 - (b[1] + bh / 2) * k; dirty = true;
}
function zoomAt(f, sx, sy) { var nk = Math.max(0.05, Math.min(7, V.k * f)); var wx = (sx - V.x) / V.k, wy = (sy - V.y) / V.k; V.k = nk; V.x = sx - wx * nk; V.y = sy - wy * nk; dirty = true; }

/* node/edge visual state */
var FILT = new Uint8Array(NT).fill(1), MATCH = null, HOOD = null, PATHN = null;
function recomputeFilter() {
  var facetSet = S.facet ? facetTables(S.facet) : null;
  for (var i = 0; i < NT; i++) { var t = T[i], ok = S.dom.has(t.d);
    if (ok && S.tags.size) { S.tags.forEach(function (tg) { var def = TAGS.filter(function (x) { return x[0] === tg; })[0]; if (def && !def[2](t)) ok = false; }); }
    if (ok && facetSet && !facetSet.has(i)) ok = false;
    FILT[i] = ok ? 1 : 0; }
  MATCH = S.q ? searchTables(S.q) : null; recomputeHood(); dirty = true;
}
function recomputeHood() {
  HOOD = null; if (S.sel === null) return; var depth = S.hood || 1, set = new Set([S.sel]), front = [S.sel];
  for (var d = 0; d < depth; d++) { var nf = []; front.forEach(function (x) { NB[x].forEach(function (y) { if (!set.has(y)) { set.add(y); nf.push(y); } }); }); front = nf; }
  HOOD = set;
}
function nodeAlpha(i) {
  if (S.view !== 'domains') {
    if (!FILT[i]) return 0.06;
    if (S.hood && HOOD && !HOOD.has(i)) return 0;
  }
  if (S.view === 'path' && PATHN) return PATHN.has(i) ? 1 : 0.12;
  if (S.hover !== null && S.hover !== undefined) { return (i === S.hover || NB[S.hover].has(i)) ? 1 : 0.12; }
  if (HOOD) return HOOD.has(i) ? 1 : 0.14;
  if (MATCH) return MATCH.has(i) ? 1 : 0.18;
  return 1;
}
function nodeColor(i) {
  var t = T[i];
  if (S.view === 'isolation') return { tenant: '#2563eb', 'tenant-root': '#1e3a8a', global: '#f59e0b', instance: '#a855f7', system: '#ef4444' }[t.s] || '#888';
  if (S.view === 'lifecycle') return LIFE[lifeClass(i)].color;
  return DOM[t.d].color;
}
var LIFE = { ephemeral: { name: 'Ephemeral (UNLOGGED)', color: '#ef4444' }, partitioned: { name: 'Partitioned (monthly/daily)', color: '#a855f7' }, append: { name: 'Append-only / audit', color: '#f59e0b' },
  soft: { name: 'Soft delete (archived_at / deleted_at)', color: '#0ea5e9' }, retention: { name: 'Retention rule documented', color: '#22c55e' }, plain: { name: 'Standard row lifecycle', color: '#94a3b8' } };
var LC = [];
function lifeClass(i) { if (LC[i]) return LC[i]; var t = T[i], names = t.c.map(function (c) { return c[0]; });
  var c = t.g.indexOf('ephemeral') >= 0 ? 'ephemeral' : t.g.indexOf('partitioned') >= 0 ? 'partitioned' : (t.g.indexOf('append-only') >= 0 || t.g.indexOf('audit') >= 0) ? 'append' : (names.indexOf('deleted_at') >= 0 || names.indexOf('archived_at') >= 0) ? 'soft' : t.rt.length ? 'retention' : 'plain';
  LC[i] = c; return c; }
function isHiEdge(g) { var s = S.hover !== null && S.hover !== undefined ? S.hover : S.sel; if (S.view === 'path' && S.path) return S.path.edges.has(g.id); return s !== null && (g.a === s || g.b === s); }

function edgeGeom(ax, ay, ar, bx, by, br, curv, self) {
  if (self) { return { type: 'loop', x: ax, y: ay - ar, r: ar + 9 }; }
  var dx = bx - ax, dy = by - ay, d = Math.sqrt(dx * dx + dy * dy) || 1, ux = dx / d, uy = dy / d, nx = -uy, ny = ux;
  var mx = (ax + bx) / 2 + nx * curv, my = (ay + by) / 2 + ny * curv;
  var sx = ax + ux * ar, sy = ay + uy * ar, ex = bx - ux * br, ey = by - uy * br;
  if (curv) { var tx = mx - ax, ty = my - ay, tl = Math.sqrt(tx * tx + ty * ty) || 1; sx = ax + tx / tl * ar; sy = ay + ty / tl * ar; tx = mx - bx; ty = my - by; tl = Math.sqrt(tx * tx + ty * ty) || 1; ex = bx + tx / tl * br; ey = by + ty / tl * br; }
  return { type: 'line', sx: sx, sy: sy, ex: ex, ey: ey, mx: mx, my: my, curv: curv, ux: ux, uy: uy };
}
function styleOf(cls) { return cls === 'tenant' ? { c: COL['--edge-tenant'], w: 1.5, d: [] } : cls === 'poly' ? { c: COL['--edge-poly'], w: 1.1, d: [2, 3] } : cls === 'inf' ? { c: COL['--edge-inf'], w: 1, d: [5, 4] } : { c: COL['--edge'], w: 1.1, d: [] }; }
function arrow(c, x, y, ux, uy, s) { c.beginPath(); c.moveTo(x, y); c.lineTo(x - ux * s - uy * s * 0.45, y - uy * s + ux * s * 0.45); c.lineTo(x - ux * s + uy * s * 0.45, y - uy * s - ux * s * 0.45); c.closePath(); c.fill(); }

function drawScene(c, view, w, h, opt) {
  opt = opt || {}; var dom = S.view === 'domains';
  c.save(); c.clearRect(0, 0, w, h); c.fillStyle = COL['--canvas']; c.fillRect(0, 0, w, h);
  c.translate(view.x, view.y); c.scale(view.k, view.k);
  var k = view.k, nodes = dom ? DN : N, vx0 = -view.x / k - 40, vy0 = -view.y / k - 40, vx1 = (w - view.x) / k + 40, vy1 = (h - view.y) / k + 40;
  var hiEdges = [], labels = [];
  /* edges */
  var list = dom ? DE : EG, batches = {};
  for (var ei = 0; ei < list.length; ei++) {
    var g = list[ei], cls = dom ? 'fk' : g.cls; if (!dom && !S.kinds[cls]) continue;
    var A = nodes[g.a], B = nodes[g.b], al = dom ? 1 : Math.min(nodeAlpha(g.a), nodeAlpha(g.b));
    if (al <= 0) continue;
    if (!opt.all && ((A.x < vx0 && B.x < vx0) || (A.x > vx1 && B.x > vx1) || (A.y < vy0 && B.y < vy0) || (A.y > vy1 && B.y > vy1))) continue;
    var hot = !dom && isHiEdge(g), hub = !dom && S.hideHubs && !hot && (HUBS.has(g.a) || HUBS.has(g.b));
    if (hot) { hiEdges.push([g, A, B, ei]); continue; }
    var key = cls + (al < 0.5 ? 'd' : '') + (hub ? 'h' : ''); (batches[key] = batches[key] || []).push([g, A, B]);
  }
  Object.keys(batches).forEach(function (key) {
    var cls = key.replace(/[dh]+$/, ''), dim = /d/.test(key.slice(cls.length)), hub = /h/.test(key.slice(cls.length)), st = dom ? { c: COL['--edge'], w: 1.4, d: [] } : styleOf(cls);
    c.strokeStyle = st.c; c.lineWidth = (st.w) / Math.max(0.6, Math.min(1, k)); c.setLineDash(st.d.map(function (x) { return x / Math.max(0.6, Math.min(1, k)); }));
    c.globalAlpha = dim ? 0.12 : hub ? 0.1 : (dom ? 0.55 : 0.5); c.beginPath();
    batches[key].forEach(function (it) { var g = it[0], A = it[1], B = it[2], ge = edgeGeom(A.x, A.y, A.r, B.x, B.y, B.r, g.curv, g.a === g.b);
      if (ge.type === 'loop') { c.moveTo(ge.x + ge.r, ge.y); c.arc(ge.x, ge.y, ge.r * 0.8, 0, Math.PI * 2); } else { c.moveTo(ge.sx, ge.sy); if (ge.curv) c.quadraticCurveTo(ge.mx, ge.my, ge.ex, ge.ey); else c.lineTo(ge.ex, ge.ey); } });
    c.stroke();
    if ((k > 0.5 || dom) && !dim && !hub) { c.setLineDash([]); c.fillStyle = st.c; c.globalAlpha = 0.75; batches[key].forEach(function (it) { var g = it[0], A = it[1], B = it[2]; if (g.a === g.b) return; var ge = edgeGeom(A.x, A.y, A.r, B.x, B.y, B.r, g.curv, false);
      var ux = ge.curv ? (ge.ex - ge.mx) : (ge.ex - ge.sx), uy = ge.curv ? (ge.ey - ge.my) : (ge.ey - ge.sy), l = Math.sqrt(ux * ux + uy * uy) || 1; arrow(c, ge.ex, ge.ey, ux / l, uy / l, (dom ? 9 : 6) / Math.max(0.7, Math.min(1.4, k))); }); }
  });
  c.setLineDash([]); c.globalAlpha = 1;
  /* highlighted edges */
  hiEdges.forEach(function (it) { var g = it[0], A = it[1], B = it[2], st = styleOf(g.cls), ge = edgeGeom(A.x, A.y, A.r, B.x, B.y, B.r, g.curv, g.a === g.b);
    c.strokeStyle = S.view === 'path' ? COL['--accent'] : st.c; c.lineWidth = (S.view === 'path' ? 3.2 : 2.2) / Math.max(0.6, Math.min(1.3, k)); c.setLineDash(st.d); c.globalAlpha = 1; c.beginPath();
    if (ge.type === 'loop') { c.arc(ge.x, ge.y, ge.r * 0.8, 0, Math.PI * 2); } else { c.moveTo(ge.sx, ge.sy); if (ge.curv) c.quadraticCurveTo(ge.mx, ge.my, ge.ex, ge.ey); else c.lineTo(ge.ex, ge.ey); } c.stroke(); c.setLineDash([]);
    if (g.a !== g.b) { c.fillStyle = c.strokeStyle; var ux = ge.curv ? (ge.ex - ge.mx) : (ge.ex - ge.sx), uy = ge.curv ? (ge.ey - ge.my) : (ge.ey - ge.sy), l = Math.sqrt(ux * ux + uy * uy) || 1; arrow(c, ge.ex, ge.ey, ux / l, uy / l, 9 / Math.max(0.7, Math.min(1.4, k)));
      /* cardinality marks: N at child, 1 at parent */
      var fs = 10 / k; c.font = '600 ' + fs + 'px ' + 'ui-monospace,Menlo,monospace'; c.textAlign = 'center'; c.textBaseline = 'middle';
      var e = g.e, par = e.nu ? '0..1' : '1', chl = e.o2o ? '0..1' : 'N';
      c.lineWidth = 3 / k; c.strokeStyle = COL['--label-halo']; c.fillStyle = COL['--label'];
      var px = ge.ex - ux / l * 16 / k, py = ge.ey - uy / l * 16 / k, qx = ge.sx + (ge.curv ? (ge.mx - ge.sx) / (Math.sqrt((ge.mx - ge.sx) * (ge.mx - ge.sx) + (ge.my - ge.sy) * (ge.my - ge.sy)) || 1) : (ge.ex - ge.sx) / (Math.sqrt((ge.ex - ge.sx) * (ge.ex - ge.sx) + (ge.ey - ge.sy) * (ge.ey - ge.sy)) || 1)) * 14 / k, qy = ge.sy + (ge.curv ? (ge.my - ge.sy) / (Math.sqrt((ge.mx - ge.sx) * (ge.mx - ge.sx) + (ge.my - ge.sy) * (ge.my - ge.sy)) || 1) : (ge.ey - ge.sy) / (Math.sqrt((ge.ex - ge.sx) * (ge.ex - ge.sx) + (ge.ey - ge.sy) * (ge.ey - ge.sy)) || 1)) * 14 / k;
      c.strokeText(par, px, py); c.fillText(par, px, py); c.strokeText(chl, qx, qy); c.fillText(chl, qx, qy);
      if (k > 0.9 || S.view === 'path') { var lbl = e.c.join(', '); c.strokeText(lbl, ge.mx || (ge.sx + ge.ex) / 2, (ge.my || (ge.sy + ge.ey) / 2) - 8 / k); c.fillText(lbl, ge.mx || (ge.sx + ge.ex) / 2, (ge.my || (ge.sy + ge.ey) / 2) - 8 / k); } } });
  if (dom) { c.font = '600 ' + (12 / k) + 'px ' + 'system-ui,sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    DE.forEach(function (g) { var A = DN[g.a], B = DN[g.b], ge = edgeGeom(A.x, A.y, A.r, B.x, B.y, B.r, g.curv, false); var lx = ge.mx, ly = ge.my; c.lineWidth = 4 / k; c.strokeStyle = COL['--label-halo']; c.fillStyle = COL['--label']; c.strokeText(g.c, lx, ly); c.fillText(g.c, lx, ly); }); }
  /* nodes */
  var showAll = S.labels || opt.labels;
  for (var i = 0; i < nodes.length; i++) {
    var n = nodes[i]; if (!opt.all && (n.x < vx0 || n.x > vx1 || n.y < vy0 || n.y > vy1)) continue;
    var a = dom ? 1 : nodeAlpha(i); if (a <= 0) continue; var col = dom ? DOM[i].color : nodeColor(i);
    c.globalAlpha = a; c.beginPath(); c.arc(n.x, n.y, n.r, 0, Math.PI * 2); c.fillStyle = col; c.fill();
    c.lineWidth = 1.2 / Math.min(1.5, Math.max(0.5, k)); c.strokeStyle = COL['--canvas']; c.stroke();
    if (!dom && S.view === 'isolation') { var rm = T[i].rl[0]; if (T[i].s === 'tenant' && (rm === 'none')) { c.lineWidth = 2.2 / k; c.strokeStyle = '#dc2626'; c.beginPath(); c.arc(n.x, n.y, n.r + 2.5 / k, 0, Math.PI * 2); c.stroke(); } else if (rm === 'tenant-custom') { c.lineWidth = 2 / k; c.strokeStyle = '#f59e0b'; c.beginPath(); c.arc(n.x, n.y, n.r + 2.5 / k, 0, Math.PI * 2); c.stroke(); } }
    if (!dom && n.pin) { c.fillStyle = COL['--canvas']; c.beginPath(); c.arc(n.x, n.y, Math.max(1.5, n.r * 0.28), 0, Math.PI * 2); c.fill(); }
    if (!dom && (i === S.sel || i === S.hover)) { c.globalAlpha = 1; c.lineWidth = 2.6 / Math.min(1.5, Math.max(0.5, k)); c.strokeStyle = COL['--accent']; c.beginPath(); c.arc(n.x, n.y, n.r + 3 / k, 0, Math.PI * 2); c.stroke(); }
    var pri = dom ? 1e9 : (i === S.sel ? 1e8 : i === S.hover ? 1e8 - 1 : (S.hover !== null && S.hover !== undefined && NB[S.hover].has(i)) || (HOOD && HOOD.has(i)) || (PATHN && PATHN.has(i)) ? 1e6 + DEG[i] : DEG[i]);
    if (dom || showAll || pri >= 1e6 || (k > 0.55 && DEG[i] >= 30) || (k > 0.9 && DEG[i] >= 12) || (k > 1.5 && DEG[i] >= 4) || k > 2.4 || (MATCH && MATCH.has(i) && MATCH.size < 40)) labels.push([i, pri, a]);
  }
  c.globalAlpha = 1;
  /* labels with collision avoidance */
  labels.sort(function (p, q) { return q[1] - p[1]; });
  var placed = [], fs2 = (dom ? 13 : 11) / k; c.font = (dom ? '650 ' : '500 ') + fs2 + 'px ' + (dom ? 'system-ui,sans-serif' : 'ui-monospace,Menlo,monospace'); c.textAlign = 'center'; c.textBaseline = 'top';
  for (var li = 0; li < labels.length; li++) { var L = labels[li], nn = nodes[L[0]], txt = dom ? (DOM[L[0]].num + ' ' + DOM[L[0]].key) : T[L[0]].n; var tw = c.measureText(txt).width, ty = nn.y + nn.r + 2 / k, tx = nn.x - tw / 2;
    var rect = [tx - 2, ty, tx + tw + 2, ty + fs2 * 1.15], clash = false;
    if (!dom || true) for (var pj = 0; pj < placed.length; pj++) { var P = placed[pj]; if (rect[0] < P[2] && rect[2] > P[0] && rect[1] < P[3] && rect[3] > P[1]) { clash = true; break; } }
    if (clash && L[1] < 1e6) continue; placed.push(rect); c.globalAlpha = Math.max(0.5, L[2]); c.lineWidth = 3 / Math.max(.5, k); c.strokeStyle = COL['--label-halo']; c.strokeText(txt, nn.x, ty); c.fillStyle = COL['--label']; c.fillText(txt, nn.x, ty);
    if (dom) { c.font = '500 ' + (11 / k) + 'px system-ui,sans-serif'; var sub = DN[L[0]].n + ' tables, ' + DN[L[0]].internal + ' internal FKs'; c.strokeText(sub, nn.x, ty + fs2 * 1.2); c.fillText(sub, nn.x, ty + fs2 * 1.2); c.font = '650 ' + fs2 + 'px system-ui,sans-serif'; } }
  c.globalAlpha = 1; c.restore();
}
function drawMini() {
  var dpr = DPR, w = mini.width, h = mini.height; mctx.clearRect(0, 0, w, h); var nodes = sceneNodes(), b = bboxOf(nodes), bw = b[2] - b[0], bh = b[3] - b[1], pad = 8 * dpr;
  var k = Math.min((w - pad * 2) / bw, (h - pad * 2) / bh), ox = (w - bw * k) / 2 - b[0] * k, oy = (h - bh * k) / 2 - b[1] * k; mini._map = { k: k, ox: ox, oy: oy, dpr: dpr };
  nodes.forEach(function (n, i) { var a = S.view === 'domains' ? 1 : nodeAlpha(i); if (a <= 0) return; mctx.globalAlpha = Math.max(.25, a); mctx.fillStyle = S.view === 'domains' ? DOM[i].color : nodeColor(i); mctx.fillRect(n.x * k + ox - 1, n.y * k + oy - 1, 2.4 * dpr, 2.4 * dpr); });
  mctx.globalAlpha = 1; var x0 = (-V.x / V.k) * k + ox, y0 = (-V.y / V.k) * k + oy, ww = (W / V.k) * k, hh = (H / V.k) * k;
  mctx.strokeStyle = COL['--accent']; mctx.lineWidth = 1.6 * dpr; mctx.strokeRect(x0, y0, ww, hh); mctx.fillStyle = 'rgba(37,99,235,.10)'; mctx.fillRect(x0, y0, ww, hh);
}
function frame() { if (dirty && S.view !== 'stats') { dirty = false; ctx.setTransform(DPR, 0, 0, DPR, 0, 0); drawScene(ctx, V, W, H, {}); drawMini(); } requestAnimationFrame(frame); }

/* ------------------------------------------------------------------ interaction */
var drag = null, ptrs = {}, pinch = null, tipEl = $('#tip');
function hitNode(sx, sy) {
  var nodes = sceneNodes(), best = null, bd = 1e9, dom = S.view === 'domains';
  for (var i = 0; i < nodes.length; i++) { if (!dom && nodeAlpha(i) < 0.2) continue; var n = nodes[i], p = w2s(n.x, n.y), dx = p[0] - sx, dy = p[1] - sy, d = Math.sqrt(dx * dx + dy * dy), r = Math.max(6, n.r * V.k) + 3; if (d <= r && d < bd) { bd = d; best = i; } }
  return best;
}
function hitEdge(sx, sy) {
  if (S.view === 'domains') return null; var best = null, bd = 6;
  for (var i = 0; i < EG.length; i++) { var g = EG[i]; if (!S.kinds[g.cls] || g.a === g.b) continue; if (Math.min(nodeAlpha(g.a), nodeAlpha(g.b)) < 0.2) continue; var A = N[g.a], B = N[g.b], p = w2s(A.x, A.y), q = w2s(B.x, B.y);
    var dx = q[0] - p[0], dy = q[1] - p[1], l2 = dx * dx + dy * dy || 1, t = Math.max(0, Math.min(1, ((sx - p[0]) * dx + (sy - p[1]) * dy) / l2)), px = p[0] + t * dx, py = p[1] + t * dy, d = Math.hypot(sx - px, sy - py); if (d < bd) { bd = d; best = i; } }
  return best;
}
function pos(e) { var r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
cv.addEventListener('pointerdown', function (e) {
  cv.setPointerCapture(e.pointerId); var p = pos(e); ptrs[e.pointerId] = p; cv.focus({ preventScroll: true });
  if (Object.keys(ptrs).length === 2) { var ks = Object.keys(ptrs), a = ptrs[ks[0]], b = ptrs[ks[1]]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: V.k }; drag = null; return; }
  var h = hitNode(p[0], p[1]); drag = { node: h, sx: p[0], sy: p[1], vx: V.x, vy: V.y, moved: false, nx: h !== null ? sceneNodes()[h].x : 0, ny: h !== null ? sceneNodes()[h].y : 0 };
  cv.classList.add('dragging');
});
cv.addEventListener('pointermove', function (e) {
  var p = pos(e); if (ptrs[e.pointerId]) ptrs[e.pointerId] = p;
  if (pinch && Object.keys(ptrs).length >= 2) { var ks = Object.keys(ptrs), a = ptrs[ks[0]], b = ptrs[ks[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]); var nk = Math.max(0.05, Math.min(7, pinch.k * d / (pinch.d || 1))); zoomAt(nk / V.k, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); return; }
  if (drag) { var dx = p[0] - drag.sx, dy = p[1] - drag.sy; if (!drag.moved && Math.hypot(dx, dy) > 4) drag.moved = true;
    if (drag.moved) { if (drag.node !== null) { var n = sceneNodes()[drag.node]; n.x = drag.nx + dx / V.k; n.y = drag.ny + dy / V.k; n.pin = true; } else { V.x = drag.vx + dx; V.y = drag.vy + dy; } dirty = true; } return; }
  var h = hitNode(p[0], p[1]); var he = h === null ? hitEdge(p[0], p[1]) : null;
  if (h !== S.hover) { S.hover = h; dirty = true; } cv.classList.toggle('hand', h !== null || he !== null); showTip(h, he, p);
});
function endPtr(e) { delete ptrs[e.pointerId]; if (Object.keys(ptrs).length < 2) pinch = null; if (!drag) return; var d = drag; drag = null; cv.classList.remove('dragging');
  if (!d.moved) { if (d.node !== null) { if (S.view === 'domains') { S.dom = new Set([d.node]); buildDomChips(); recomputeFilter(); setView('graph'); fit(N.filter(function (n) { return FILT[n.i]; })); } else selectTable(d.node, true); } else { var he = hitEdge(d.sx, d.sy); if (he !== null) { flash('FK ' + edgeText(EG[he])); } else if (S.sel !== null && S.view !== 'domains') { S.hood = 0; clearSel(); } } } }
cv.addEventListener('pointerup', endPtr); cv.addEventListener('pointercancel', endPtr);
cv.addEventListener('pointerleave', function () { if (S.hover !== null) { S.hover = null; dirty = true; } tipEl.style.display = 'none'; });
cv.addEventListener('wheel', function (e) { e.preventDefault(); var p = pos(e); zoomAt(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016)), p[0], p[1]); }, { passive: false });
cv.addEventListener('dblclick', function (e) { var p = pos(e), h = hitNode(p[0], p[1]); if (h !== null && S.view !== 'domains') { S.hood = 1; selectTable(h, true); recomputeFilter(); fit(Array.from(HOOD).map(function (i) { return N[i]; }), 80); } else if (h === null) fit(); });
cv.addEventListener('keydown', function (e) {
  var st = 60; if (e.key === 'ArrowLeft') { V.x += st; } else if (e.key === 'ArrowRight') { V.x -= st; } else if (e.key === 'ArrowUp') { V.y += st; } else if (e.key === 'ArrowDown') { V.y -= st; }
  else if (e.key === '+' || e.key === '=') zoomAt(1.25, W / 2, H / 2); else if (e.key === '-') zoomAt(0.8, W / 2, H / 2); else if (e.key === '0') fit();
  else if (e.key === '[' || e.key === ']') { if (S.sel !== null) { var nb = Array.from(NB[S.sel]).sort(function (a, b) { return DEG[b] - DEG[a]; }); if (nb.length) { var cur = nb.indexOf(S.cycle); var nx = nb[(cur + (e.key === ']' ? 1 : -1) + nb.length) % nb.length]; S.cycle = nx; S.hover = nx; showTipFor(nx); } } }
  else if (e.key === 'Enter') { var t = S.hover !== null ? S.hover : S.sel; if (t !== null && t !== undefined) selectTable(t, true); } else return;
  e.preventDefault(); dirty = true; });
function edgeText(g) { var e = g.e; return T[g.a].n + '.' + (e.c.join(',') || 'fk') + ' -> ' + T[g.b].n + (e.r && e.r.length ? '.' + e.r.join(',') : '') + ' [' + g.cls + (e.od ? ', ON DELETE ' + e.od : '') + ']'; }
function showTipFor(i) { var p = w2s(N[i].x, N[i].y); showTip(i, null, [p[0] + 10, p[1] + 10]); }
function showTip(h, he, p) {
  if (h === null && he === null) { tipEl.style.display = 'none'; return; } var html;
  if (S.view === 'domains' && h !== null) { var d = DOM[h]; html = '<b>' + esc(d.num + ' ' + d.key) + '</b><br>' + DN[h].n + ' tables, ' + DN[h].internal + ' internal FKs<br><span class="note">click to filter the graph to this domain</span>'; }
  else if (h !== null) { var t = T[h]; html = '<b>' + esc(t.n) + '</b> <span class="note">' + esc(DOM[t.d].key) + ' / ' + esc(t.s) + '</span><br>' + t.c.length + ' columns, ' + OUT[h].length + ' out, ' + INN[h].length + ' in' + (t.p ? '<br><span class="note">' + esc(t.p.slice(0, 140)) + '</span>' : ''); }
  else { html = '<b>FK</b> ' + esc(edgeText(EG[he])); }
  tipEl.innerHTML = html; tipEl.style.display = 'block'; var mw = $('#main').getBoundingClientRect(); tipEl.style.left = Math.min(p[0] + 14, mw.width - 350) + 'px'; tipEl.style.top = Math.min(p[1] + 14, mw.height - 90) + 'px';
}
mini.addEventListener('pointerdown', function (e) { mini.setPointerCapture(e.pointerId); miniMove(e); mini._drag = true; });
mini.addEventListener('pointermove', function (e) { if (mini._drag) miniMove(e); });
mini.addEventListener('pointerup', function () { mini._drag = false; });
function miniMove(e) { var r = mini.getBoundingClientRect(), m = mini._map; if (!m) return; var x = (e.clientX - r.left) * DPR, y = (e.clientY - r.top) * DPR, wx = (x - m.ox) / m.k, wy = (y - m.oy) / m.k; V.x = W / 2 - wx * V.k; V.y = H / 2 - wy * V.k; dirty = true; }
function panTo(i) { var n = sceneNodes()[i], p = w2s(n.x, n.y); if (p[0] < 60 || p[0] > W - 60 || p[1] < 60 || p[1] > H - 60) { V.x = W / 2 - n.x * V.k; V.y = H / 2 - n.y * V.k; dirty = true; } }

/* ------------------------------------------------------------------ search */
var COLS_IDX = [], TYPES = {}, EVS = {}, ATS = {};
T.forEach(function (t, i) { t.c.forEach(function (c) { COLS_IDX.push([i, c]); var ty = c[1].replace(/\(.*?\)/g, '').toLowerCase(); (TYPES[ty] = TYPES[ty] || new Set()).add(i); });
  t.ev.forEach(function (x) { (EVS[x] = EVS[x] || new Set()).add(i); }); t.at.forEach(function (x) { (ATS[x] = ATS[x] || new Set()).add(i); }); });
function facetTables(f) { var src = f.kind === 'type' ? TYPES : f.kind === 'event' ? EVS : ATS; return src[f.value] || new Set(); }
function searchTables(q) { q = q.toLowerCase(); var s = new Set(); T.forEach(function (t, i) { if (t.n.toLowerCase().indexOf(q) >= 0 || (t.p && t.p.toLowerCase().indexOf(q) >= 0 && q.length > 3)) s.add(i); });
  COLS_IDX.forEach(function (x) { if (x[1][0].toLowerCase().indexOf(q) >= 0 || (x[0] + '.' + x[1][0]).indexOf(q) >= 0) s.add(x[0]); });
  Object.keys(EVS).forEach(function (k) { if (k.toLowerCase().indexOf(q) >= 0) EVS[k].forEach(function (i) { s.add(i); }); }); Object.keys(ATS).forEach(function (k) { if (k.toLowerCase().indexOf(q) >= 0) ATS[k].forEach(function (i) { s.add(i); }); });
  return s; }
function renderResults() {
  var box = $('#results'), q = S.q.trim(); if (!q) { box.classList.remove('on'); box.innerHTML = ''; return; } var ql = q.toLowerCase(), h = '', n = 0;
  var tabs = T.filter(function (t) { return t.n.toLowerCase().indexOf(ql) >= 0; }).sort(function (a, b) { var as = a.n.toLowerCase().indexOf(ql) === 0 ? 0 : 1, bs = b.n.toLowerCase().indexOf(ql) === 0 ? 0 : 1; return as - bs || a.n.length - b.n.length; }).slice(0, 12);
  if (tabs.length) h += '<h4>Tables</h4>' + tabs.map(function (t) { return '<button class="res" data-t="' + esc(t.n) + '" role="option"><span class="mono">' + hi(t.n, q) + '</span><span class="m">' + esc(DOM[t.d].key) + '</span></button>'; }).join('');
  var cols = []; for (var i = 0; i < COLS_IDX.length && cols.length < 18; i++) { var x = COLS_IDX[i], t2 = T[x[0]], nm = x[1][0].toLowerCase(); if (nm.indexOf(ql) >= 0 || (t2.n.toLowerCase() + '.' + nm).indexOf(ql) >= 0) cols.push(x); }
  if (cols.length) h += '<h4>Columns</h4>' + cols.map(function (x) { return '<button class="res" data-t="' + esc(T[x[0]].n) + '" data-c="' + esc(x[1][0]) + '" role="option"><span class="mono">' + esc(T[x[0]].n) + '.' + hi(x[1][0], q) + '</span><span class="m">' + esc(x[1][1]) + '</span></button>'; }).join('');
  var tys = Object.keys(TYPES).filter(function (k) { return k.indexOf(ql) >= 0; }).sort(function (a, b) { return TYPES[b].size - TYPES[a].size; }).slice(0, 6);
  if (tys.length) h += '<h4>Types</h4>' + tys.map(function (k) { return '<button class="res" data-f="type" data-v="' + esc(k) + '" role="option"><span class="mono">' + hi(k, q) + '</span><span class="m">' + TYPES[k].size + ' tables</span></button>'; }).join('');
  var evs = Object.keys(EVS).filter(function (k) { return k.toLowerCase().indexOf(ql) >= 0; }).slice(0, 10);
  if (evs.length) h += '<h4>Events</h4>' + evs.map(function (k) { return '<button class="res" data-f="event" data-v="' + esc(k) + '" role="option"><span class="mono">' + hi(k, q) + '</span><span class="m">' + EVS[k].size + ' tables</span></button>'; }).join('');
  var ats = Object.keys(ATS).filter(function (k) { return k.toLowerCase().indexOf(ql) >= 0; }).slice(0, 10);
  if (ats.length) h += '<h4>Permission atoms</h4>' + ats.map(function (k) { return '<button class="res" data-f="atom" data-v="' + esc(k) + '" role="option"><span class="mono">' + hi(k, q) + '</span><span class="m">' + ATS[k].size + ' tables</span></button>'; }).join('');
  if (!h) h = '<div class="count">No match for "' + esc(q) + '"</div>'; box.innerHTML = h; box.classList.add('on');
}

/* ------------------------------------------------------------------ sidebar */
function buildDomChips() {
  $('#domchips').innerHTML = DOM.map(function (d, i) { return '<button class="chip" style="--c:' + d.color + '" data-d="' + i + '" aria-pressed="' + S.dom.has(i) + '" title="' + esc(d.name) + '"><span class="dot"></span>' + esc(d.num + ' ' + d.key.split('-')[0]) + '</button>'; }).join('');
  $('#tagchips').innerHTML = TAGS.map(function (t) { return '<button class="chip tag" data-g="' + t[0] + '" aria-pressed="' + S.tags.has(t[0]) + '">' + esc(t[1]) + '</button>'; }).join('');
  var f = S.facet; $('#facet').innerHTML = f ? '<div class="facet">Filter ' + esc(f.kind) + ': <code>' + esc(f.value) + '</code> (' + facetTables(f).size + ' tables)<button aria-label="Remove filter" data-x="1">&times;</button></div>' : '';
}
function listItems() { var items = []; for (var i = 0; i < NT; i++) if (FILT[i] && (!MATCH || MATCH.has(i))) items.push(i); items.sort(function (a, b) { return T[a].n < T[b].n ? -1 : 1; }); return items; }
function renderList() {
  var items = listItems(); $('#count').textContent = items.length + ' of ' + NT + ' tables';
  $('#list').innerHTML = items.map(function (i) { var t = T[i]; return '<button class="row" role="listitem" data-t="' + esc(t.n) + '" style="--c:' + DOM[t.d].color + '" aria-current="' + (i === S.sel) + '"><span class="dot"></span><span class="nm">' + esc(t.n) + '</span><span class="meta">' + t.c.length + ' cols' + (t.g.indexOf('partitioned') >= 0 ? ' · P' : '') + (t.ro ? ' · ref' : '') + '</span></button>'; }).join('');
}
function updateCurrentRow() { $$('#list .row').forEach(function (r) { r.setAttribute('aria-current', S.sel !== null && r.dataset.t === T[S.sel].n ? 'true' : 'false'); }); var cur = $('#list .row[aria-current="true"]'); if (cur) cur.scrollIntoView({ block: 'nearest' }); }

/* ------------------------------------------------------------------ drawer */
function fmtNull(n) { return n === 1 ? 'yes' : n === 0 ? 'no' : '?'; }
function tlink(n, txt) { return TI[n] !== undefined ? '<a href="#table=' + esc(n) + '" data-t="' + esc(n) + '">' + esc(txt || n) + '</a>' : esc(txt || n); }
function relLine(g, dir) { var e = g.e, other = dir === 'out' ? T[g.b].n : T[g.a].n; var cols = e.c.join(', '); var kind = g.cls === 'tenant' ? 'tenant composite FK' : g.cls === 'poly' ? 'polymorphic' : g.cls === 'inf' ? 'inferred' : 'FK';
  var card = dir === 'out' ? ('N : ' + (e.nu ? '0..1' : '1')) : ('N : ' + (e.nu ? '0..1' : '1'));
  return '<li>' + (dir === 'out' ? '<code>' + esc(cols) + '</code> &rarr; ' + tlink(other) : tlink(other) + '.<code>' + esc(cols) + '</code> &rarr; this') + ' <span class="badge ' + (g.cls === 'inf' ? 'inf' : '') + '">' + kind + '</span>' + (e.od ? ' <span class="note">ON DELETE ' + esc(e.od) + '</span>' : '') + (e.o2o ? ' <span class="note">1:1</span>' : '') + '</li>'; }
function openDrawer(i, hlcol) {
  var t = T[i], d = DOM[t.d], app = $('#app'); app.classList.add('drawer-open');
  var nFK = t.f.length, outs = OUT[i].map(function (x) { return EG[x]; }), ins = INN[i].map(function (x) { return EG[x]; });
  var uqCols = {}; t.uq.forEach(function (u) { if (u[0].length === 1) uqCols[u[0][0]] = 1; });
  var h = '<div class="dh"><div class="title"><h2>' + esc(t.n) + '</h2><button class="x" aria-label="Close details" data-close="1">&times;</button></div><div class="badges"><span class="badge dom" style="--c:' + d.color + '">' + esc(d.num + ' ' + d.key) + '</span><span class="badge">' + esc(t.s) + '</span>' + t.g.map(function (g) { return '<span class="badge">' + esc(g) + '</span>'; }).join('') + (t.ro ? '<span class="badge inf">reference-only copy, owner ' + esc(DOM[t.ow].key) + '</span>' : '') + '</div>'
    + '<div class="dact"><button class="ibtn" data-copy="name">Copy name</button><button class="ibtn" data-copy="ddl">Copy DDL summary</button><button class="ibtn" data-copy="mermaid">Copy Mermaid (neighbourhood)</button><button class="ibtn" data-copy="link">Permalink</button></div></div><div class="db">';
  if (t.p) h += '<p class="purpose">' + esc(t.p) + '</p>';
  h += '<dl class="kv"><dt>Columns</dt><dd>' + t.c.length + ' (' + t.c.filter(function (c) { return c[5] & 2; }).length + ' FK)</dd><dt>PK</dt><dd>' + (t.pk.length ? t.pk.map(function (x) { return '<code>' + esc(x) + '</code>'; }).join(', ') + (t.pi ? ' <span class="note">(inferred)</span>' : '') : '<span class="note">not stated</span>') + '</dd><dt>Source</dt><dd><a href="../../data-model/' + esc(t.src[0]) + '#' + esc(t.src[2]) + '">' + esc(t.src[0]) + '</a> line ' + t.src[1] + (t.src[3] ? ', section ' + esc(t.src[3]) : '') + '<br><a href="../tables/' + esc(d.num + '-' + d.key) + '.md#' + esc(t.n.replace(/\./g, '')) + '">reference doc</a></dd></dl>';
  h += '<details open><summary>Columns <span class="n">' + t.c.length + '</span></summary><table class="cols"><thead><tr><th>Name</th><th>Type</th><th>Null</th><th>Default</th><th>Notes</th></tr></thead><tbody>' + t.c.map(function (c) {
    var b = ''; if (c[5] & 1) b += '<span class="badge pk">PK</span> '; if (c[5] & 2) b += '<span class="badge fk">FK</span> '; if (c[5] & 4) b += '<span class="badge uk">UK</span> ';
    var ref = (c[5] & 2) && c[6] ? '<br><span class="note">&rarr; ' + tlink(c[6], c[6] + (c[7] ? '.' + c[7] : '')) + ((c[5] & 8) ? ' (inferred)' : '') + '</span>' : '';
    return '<tr' + (hlcol === c[0] ? ' class="hl" id="hlrow"' : '') + '><td class="cn">' + esc(c[0]) + '<br>' + b + '</td><td class="ty">' + esc(c[1]) + ((c[5] & 16) ? '<span title="type inferred from the name">~</span>' : '') + '</td><td>' + fmtNull(c[2]) + '</td><td class="ty">' + esc(c[3] || '') + '</td><td>' + esc(c[4]) + ref + '</td></tr>'; }).join('') + '</tbody></table></details>';
  h += '<details open><summary>Constraints <span class="n">' + (t.uq.length + t.ck.length + nFK) + '</span></summary><ul class="plain">' + t.f.map(function (f) { return '<li><span class="badge ' + (f.length > 5 && f[5] ? 'inf' : 'fk') + '">' + (f[4] === 'tenant' ? 'tenant FK' : f[4] === 'composite' ? 'composite FK' : 'FK') + (f[5] ? ' inferred' : '') + '</span> <code>(' + esc(f[0].join(', ')) + ')</code> &rarr; ' + tlink(f[1]) + '<code>(' + esc((f[2] || []).join(', ')) + ')</code>' + (f[3] ? ' <span class="note">ON DELETE ' + esc(f[3]) + '</span>' : '') + '</li>'; }).join('')
    + t.uq.map(function (u) { return '<li><span class="badge uk">UNIQUE</span> <code>(' + esc(u[0].join(', ')) + ')</code>' + (u[1] ? ' <span class="note">WHERE ' + esc(u[1]) + '</span>' : '') + '</li>'; }).join('')
    + t.ck.map(function (c) { return '<li><span class="badge">CHECK</span> <code>' + esc(c) + '</code></li>'; }).join('') + (!(nFK + t.uq.length + t.ck.length) ? '<li class="note">none parsed</li>' : '') + '</ul>' + (t.po.length ? '<p class="note">Polymorphic references (no FK): ' + t.po.map(function (p) { return '<code>' + esc(p[0]) + '/' + esc(p[1]) + '</code>' + (p[2].length ? ' &rarr; ' + p[2].map(function (x) { return tlink(x); }).join(', ') : ''); }).join('; ') + '</p>' : '') + '</details>';
  h += '<details><summary>Indexes <span class="n">' + t.ix.length + '</span></summary>' + (t.ix.length ? '<table class="cols"><thead><tr><th>Index</th><th>Columns</th><th>Serves</th></tr></thead><tbody>' + t.ix.map(function (x) { return '<tr><td class="cn">' + (x[3] ? '<span class="badge uk">UQ</span> ' : '') + esc(x[0] || '') + (x[4] ? ' <span class="note">' + esc(x[4]) + '</span>' : '') + '</td><td class="ty">(' + esc(x[1].join(', ')) + ')' + (x[2] ? '<br>WHERE ' + esc(x[2]) : '') + '</td><td>' + esc(x[5] || '') + '</td></tr>'; }).join('') + '</tbody></table>' : '<p class="note">none parsed</p>') + '</details>';
  h += '<details open><summary>Relationships <span class="n">' + outs.length + ' out, ' + ins.length + ' in</span></summary><div style="margin:6px 0"><span class="note">Graph neighbourhood:&nbsp;</span><span class="seg" role="group" aria-label="Neighbourhood"><button data-hood="0" aria-pressed="' + (S.hood === 0) + '">Dim others</button><button data-hood="1" aria-pressed="' + (S.hood === 1) + '">Depth 1</button><button data-hood="2" aria-pressed="' + (S.hood === 2) + '">Depth 2</button></span></div>'
    + '<b>Outgoing</b><ul class="plain">' + (outs.map(function (g) { return relLine(g, 'out'); }).join('') || '<li class="note">none</li>') + '</ul><b>Incoming</b> <span class="note">(' + ins.length + ')</span><ul class="plain">' + (ins.slice(0, 80).map(function (g) { return relLine(g, 'in'); }).join('') || '<li class="note">none</li>') + (ins.length > 80 ? '<li class="note">... ' + (ins.length - 80) + ' more</li>' : '') + '</ul>'
    + (function () { var two = new Set(); NB[i].forEach(function (a) { NB[a].forEach(function (b) { if (b !== i && !NB[i].has(b)) two.add(b); }); }); return '<p class="note">Depth 2 reaches ' + two.size + ' more tables.</p>'; })() + '</details>';
  var lc = '';
  if (t.pt.length) lc += '<dt>Partitioning</dt><dd>' + t.pt.map(esc).join('<br>') + '</dd>'; if (t.rl[0]) lc += '<dt>RLS</dt><dd><b>' + esc(t.rl[0]) + '</b>' + (t.rl[1] ? '<br>' + esc(t.rl[1]) : '') + '</dd>'; if (t.rt.length) lc += '<dt>Retention</dt><dd>' + t.rt.map(esc).join('<br>') + '</dd>';
  h += '<details open><summary>Isolation and lifecycle</summary><dl class="kv"><dt>Scope</dt><dd>' + esc(t.s) + '</dd>' + lc + '</dl></details>';
  if (t.jb.length) h += '<details><summary>JSONB schemas <span class="n">' + t.jb.length + '</span></summary>' + t.jb.map(function (j) { return '<p><code>' + esc(j[0]) + '</code>' + (j[2] ? ' <span class="badge">v' + j[2] + '</span>' : '') + (j[1] ? '<br><span class="note">' + esc(j[1]) + '</span>' : '') + '</p>' + j[3].map(function (dc) { return '<p class="note"><b>' + esc(dc[0]) + '</b><br>' + esc(dc[1]) + '</p>' + (dc[2] ? '<pre class="code">' + esc(dc[2]) + '</pre>' : ''); }).join(''); }).join('') + '</details>';
  h += '<details><summary>Events emitted <span class="n">' + t.ev.length + '</span></summary><ul class="plain">' + (t.ev.map(function (x) { return '<li><button class="chip tag" data-f="event" data-v="' + esc(x) + '" style="border-radius:6px">' + esc(x) + '</button></li>'; }).join('') || '<li class="note">none documented</li>') + '</ul></details>';
  h += '<details><summary>Permission atoms <span class="n">' + t.at.length + '</span></summary><ul class="plain">' + (t.at.map(function (x) { return '<li><button class="chip tag" data-f="atom" data-v="' + esc(x) + '" style="border-radius:6px">' + esc(x) + '</button></li>'; }).join('') || '<li class="note">none documented</li>') + '</ul></details>';
  if (t.fl.length) h += '<p class="note">Parse notes: ' + esc(t.fl.join(', ')) + '</p>';
  h += '</div>'; var dr = $('#drawer'); dr.innerHTML = h; dr.scrollTop = 0; var hl = $('#hlrow'); if (hl) hl.scrollIntoView({ block: 'center' }); resize(); dirty = true;
}
function closeDrawer() { $('#app').classList.remove('drawer-open'); $('#drawer').innerHTML = ''; resize(); }
function ddl(i) { var t = T[i], L = t.c.map(function (c) { return '  ' + c[0] + ' ' + c[1] + (c[2] === 0 ? ' NOT NULL' : '') + (c[3] ? ' DEFAULT ' + c[3] : ''); });
  if (t.pk.length) L.push('  PRIMARY KEY (' + t.pk.join(', ') + ')'); t.uq.forEach(function (u) { L.push('  UNIQUE (' + u[0].join(', ') + ')' + (u[1] ? ' -- WHERE ' + u[1] : '')); }); t.f.forEach(function (f) { L.push('  FOREIGN KEY (' + f[0].join(', ') + ') REFERENCES ' + f[1] + (f[2] && f[2].length ? ' (' + f[2].join(', ') + ')' : '') + (f[3] ? ' ON DELETE ' + f[3] : '') + (f[5] ? ' -- inferred' : '')); }); t.ck.forEach(function (c) { L.push('  CHECK (' + c + ')'); });
  var s = '-- ' + DOM[t.d].key + ' / ' + t.s + (t.g.length ? ' / ' + t.g.join(', ') : '') + '\nCREATE TABLE ' + t.n + ' (\n' + L.join(',\n') + '\n);'; t.ix.forEach(function (x) { s += '\nCREATE ' + (x[3] ? 'UNIQUE ' : '') + 'INDEX ' + (x[0] || '') + ' ON ' + t.n + ' (' + x[1].join(', ') + ')' + (x[2] ? ' WHERE ' + x[2] : '') + ';'; }); return s + '\n-- generated summary of the data-model doc, not the migration'; }
function mermaidOf(i) { var set = [i].concat(Array.from(NB[i])).slice(0, 40), ns = new Set(set), L = ['erDiagram'], id = function (n) { return n.replace(/[^A-Za-z0-9_]/g, '_'); };
  set.forEach(function (x) { var t = T[x]; L.push('  ' + id(t.n) + ' {'); t.c.filter(function (c) { return c[5] & 3; }).slice(0, 14).forEach(function (c) { L.push('    ' + c[1].replace(/\(.*?\)/g, '').replace(/\[\]/g, '_array').replace(/[^A-Za-z0-9_]/g, '_') + ' ' + c[0] + ((c[5] & 1) ? ((c[5] & 2) ? ' PK,FK' : ' PK') : ' FK')); }); L.push('  }'); });
  EG.forEach(function (g) { if (g.cls === 'poly') return; if (ns.has(g.a) && ns.has(g.b) && (g.a === i || g.b === i)) L.push('  ' + id(T[g.b].n) + ' ' + (g.e.nu ? '|o' : '||') + (g.cls === 'inf' ? '..' : '--') + 'o{ ' + id(T[g.a].n) + ' : "' + g.e.c.join(',').replace(/"/g, '') + '"'); }); return L.join('\n'); }
function copy(txt, msg) { function done() { flash(msg || 'Copied'); } if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, fallback); else fallback(); function fallback() { var ta = document.createElement('textarea'); ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); } catch (e) { } document.body.removeChild(ta); done(); } }
function flash(m) { var t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(flash._t); flash._t = setTimeout(function () { t.classList.remove('on'); }, 1800); }

/* ------------------------------------------------------------------ selection */
function selectTable(i, pan, col) { if (typeof i === 'string') i = TI[i]; if (i === undefined) return; S.sel = i; S.cycle = undefined; recomputeHood(); openDrawer(i, col); updateCurrentRow(); if (pan && S.view !== 'domains') panTo(i); syncHash(); dirty = true; }
function clearSel() { S.sel = null; S.hood = 0; HOOD = null; closeDrawer(); updateCurrentRow(); syncHash(); dirty = true; }

/* ------------------------------------------------------------------ views */
function setView(v, noHash) {
  S.view = v; $$('#tabs button').forEach(function (b) { b.setAttribute('aria-selected', b.dataset.view === v ? 'true' : 'false'); });
  var stats = v === 'stats'; $('#stats').style.display = stats ? 'block' : 'none'; cv.style.visibility = stats ? 'hidden' : 'visible'; mini.style.display = stats ? 'none' : ''; $('#toolbar').style.display = stats ? 'none' : '';
  $('#pathcard').hidden = v !== 'path'; $('#legend').style.display = stats ? 'none' : '';
  if (v === 'path') buildPathCard(); renderLegend(); if (stats) renderStats(); if (v === 'domains') { fit(DN, 90); } else if (!stats) { if (!noHash) { } }
  if (v === 'path') computePath(); else { PATHN = null; S.path = null; }
  if (!noHash) syncHash(); resize(); if (v === 'domains') fit(DN, 90); dirty = true;
}
function renderLegend() {
  var el = $('#legend'), v = S.view, h = '';
  var kinds = '<div class="grp"><b>Edges</b></div>' + [['fk', 'FK (single column)', ''], ['tenant', 'Composite tenant FK (workspace_id, x_id)', 't'], ['poly', 'Polymorphic reference (type + id)', 'p'], ['inf', 'Inferred / ERD-only', 'i']].map(function (k) { return '<label class="lg"><input type="checkbox" data-k="' + k[0] + '"' + (S.kinds[k[0]] ? ' checked' : '') + '><span class="sw ' + k[2] + '"></span>' + k[1] + ' <span class="note">' + EG.filter(function (g) { return g.cls === k[0]; }).length + '</span></label>'; }).join('') + '<div class="note" style="margin-top:4px">Arrow points to the parent. Hover or select a table to see N : 1 marks.</div>';
  if (v === 'graph' || v === 'path') { h = '<h3>' + (v === 'path' ? 'Relationship graph' : 'Domains') + '</h3>' + DOM.map(function (d) { return '<div class="lg"><span class="nd" style="--c:' + d.color + '"></span>' + esc(d.num + ' ' + d.name) + '</div>'; }).join('') + kinds; }
  else if (v === 'domains') { h = '<h3>Domain map</h3><div class="note">Node size = number of tables. Arrow labels = FK count from child domain to parent domain (explicit FKs, inferred ones excluded). Click a domain to filter the graph to it.</div>'; }
  else if (v === 'isolation') {
    var sc = {}; T.forEach(function (t) { (sc[t.s] = sc[t.s] || []).push(t); }); var names = { tenant: 'Tenant-scoped (workspace_id + RLS)', 'tenant-root': 'Tenant root', global: 'Global (no tenant)', instance: 'Instance-level (read-only to tenants)', system: 'System-only (no tenant policy)' };
    h = '<h3>Isolation view</h3>' + ['tenant', 'tenant-root', 'global', 'instance', 'system'].filter(function (k) { return sc[k]; }).map(function (k) { return '<div class="lg"><span class="nd" style="--c:' + nodeColorByScope(k) + '"></span><b>' + (sc[k] || []).length + '</b> ' + names[k] + '</div>'; }).join('')
      + '<div class="lg"><span class="nd" style="--c:transparent;border:2px solid #f59e0b;width:9px;height:9px"></span>' + T.filter(function (t) { return t.rl[0] === 'tenant-custom'; }).length + ' with custom RLS</div><div class="lg"><span class="nd" style="--c:transparent;border:2px solid #dc2626;width:9px;height:9px"></span>' + T.filter(function (t) { return t.s === 'tenant' && t.rl[0] === 'none'; }).length + ' tenant tables with no RLS mode parsed</div>'
      + '<div class="grp"><b>Not tenant-scoped</b></div><ul>' + T.map(function (t, i) { return [t, i]; }).filter(function (x) { return x[0].s !== 'tenant'; }).sort(function (a, b) { return a[0].s < b[0].s ? -1 : 1; }).map(function (x) { return '<li><button data-t="' + esc(x[0].n) + '">' + esc(x[0].n) + '</button><span class="n">' + esc(x[0].s) + (x[0].rl[0] ? ', rls ' + esc(x[0].rl[0]) : '') + '</span></li>'; }).join('') + '</ul>' + kinds;
  } else if (v === 'lifecycle') {
    var groups = {}; T.forEach(function (t, i) { (groups[lifeClass(i)] = groups[lifeClass(i)] || []).push(i); });
    h = '<h3>Lifecycle view</h3>' + Object.keys(LIFE).map(function (k) { var l = groups[k] || []; return '<div class="grp"><div class="lg"><span class="nd" style="--c:' + LIFE[k].color + '"></span><b>' + l.length + '</b> ' + LIFE[k].name + '</div>' + (k !== 'plain' && k !== 'soft' ? '<ul>' + l.map(function (i) { return '<li><button data-t="' + esc(T[i].n) + '">' + esc(T[i].n) + '</button><span class="n">' + esc((T[i].rt[0] || T[i].pt[0] || '').slice(0, 70)) + '</span></li>'; }).join('') + '</ul>' : '') + '</div>'; }).join('');
  } else h = '';
  el.innerHTML = h ? '<button class="ibtn" style="float:right;padding:0 7px" data-leg="1" aria-label="Collapse legend" aria-expanded="' + !S.legMin + '">' + (S.legMin ? '+' : '&minus;') + '</button>' + (S.legMin ? '<b>Legend</b>' : h) : '';
}
function nodeColorByScope(k) { return { tenant: '#2563eb', 'tenant-root': '#1e3a8a', global: '#f59e0b', instance: '#a855f7', system: '#ef4444' }[k]; }
function renderStats() {
  var rows = DOM.map(function (d, di) { var ts = T.filter(function (t) { return t.d === di; }); var cols = 0, fks = 0, ix = 0, jb = 0, ev = new Set(), at = new Set(), part = 0;
    ts.forEach(function (t) { cols += t.c.length; fks += t.f.length; ix += t.ix.length; jb += t.jb.length; t.ev.forEach(function (x) { ev.add(x); }); t.at.forEach(function (x) { at.add(x); }); if (t.g.indexOf('partitioned') >= 0) part++; }); return { d: d, n: ts.length, cols: cols, fks: fks, ix: ix, jb: jb, ev: ev.size, at: at.size, part: part }; });
  var tot = rows.reduce(function (a, r) { ['n', 'cols', 'fks', 'ix', 'jb', 'part'].forEach(function (k) { a[k] += r[k]; }); return a; }, { n: 0, cols: 0, fks: 0, ix: 0, jb: 0, part: 0 }); var maxn = Math.max.apply(null, rows.map(function (r) { return r.n; }));
  var scopes = {}; T.forEach(function (t) { scopes[t.s] = (scopes[t.s] || 0) + 1; }); var kindc = {}; EG.forEach(function (g) { kindc[g.cls] = (kindc[g.cls] || 0) + 1; });
  var top = T.map(function (t, i) { return [t.n, INN[i].length]; }).sort(function (a, b) { return b[1] - a[1]; }).slice(0, 12), widest = T.map(function (t) { return [t.n, t.c.length]; }).sort(function (a, b) { return b[1] - a[1]; }).slice(0, 8);
  $('#stats').innerHTML = '<h2>Statistics</h2><div class="note">Generated ' + esc(D.meta.generated) + ' from docs/data-model. Counts come from the extractor and are lower bounds where prose was ambiguous.</div>'
    + '<div class="cards"><div class="card"><b>' + tot.n + '</b><span>tables</span></div><div class="card"><b>' + tot.cols + '</b><span>columns</span></div><div class="card"><b>' + EG.filter(function (g) { return g.cls === 'fk' || g.cls === 'tenant'; }).length + '</b><span>explicit FKs (' + (kindc.tenant || 0) + ' tenant composite)</span></div><div class="card"><b>' + tot.ix + '</b><span>indexes</span></div><div class="card"><b>' + tot.jb + '</b><span>JSONB columns</span></div><div class="card"><b>' + tot.part + '</b><span>partitioned tables</span></div></div>'
    + '<table><thead><tr><th>Domain</th><th>Tables</th><th>Columns</th><th>FKs</th><th>Indexes</th><th>JSONB</th><th>Events</th><th>Atoms</th><th>Partitioned</th></tr></thead><tbody>' + rows.map(function (r) { return '<tr><td><span class="bar" style="--c:' + r.d.color + ';width:' + Math.round(r.n / maxn * 90) + 'px"></span>' + esc(r.d.num + ' ' + r.d.name) + '</td><td>' + r.n + '</td><td>' + r.cols + '</td><td>' + r.fks + '</td><td>' + r.ix + '</td><td>' + r.jb + '</td><td>' + r.ev + '</td><td>' + r.at + '</td><td>' + r.part + '</td></tr>'; }).join('') + '<tr><th>Total</th><th>' + tot.n + '</th><th>' + tot.cols + '</th><th>' + tot.fks + '</th><th>' + tot.ix + '</th><th>' + tot.jb + '</th><th></th><th></th><th>' + tot.part + '</th></tr></tbody></table>'
    + '<div style="display:flex;gap:40px;flex-wrap:wrap"><div><b>Scope</b><table>' + Object.keys(scopes).map(function (k) { return '<tr><td>' + esc(k) + '</td><td>' + scopes[k] + '</td></tr>'; }).join('') + '</table></div><div><b>Most referenced tables</b><table>' + top.map(function (x) { return '<tr><td><a href="#table=' + esc(x[0]) + '" data-t="' + esc(x[0]) + '">' + esc(x[0]) + '</a></td><td>' + x[1] + '</td></tr>'; }).join('') + '</table></div><div><b>Widest tables</b><table>' + widest.map(function (x) { return '<tr><td><a href="#table=' + esc(x[0]) + '" data-t="' + esc(x[0]) + '">' + esc(x[0]) + '</a></td><td>' + x[1] + '</td></tr>'; }).join('') + '</table></div><div><b>Edge classes</b><table>' + Object.keys(kindc).map(function (k) { return '<tr><td>' + esc(k) + '</td><td>' + kindc[k] + '</td></tr>'; }).join('') + '</table></div></div>';
}
/* path finder */
function buildPathCard() {
  var el = $('#pathcard'); if (el._built) { $('#pf-from').value = S.from; $('#pf-to').value = S.to; return; } el._built = true;
  el.innerHTML = '<h3 style="margin:0 0 4px;font-size:14px">Path finder</h3><div class="note">Shortest chain of FKs between two tables.</div><datalist id="tl">' + T.map(function (t) { return '<option value="' + esc(t.n) + '">'; }).join('') + '</datalist>'
    + '<label for="pf-from">From</label><input type="text" id="pf-from" list="tl" autocomplete="off" spellcheck="false" placeholder="e.g. issues"><label for="pf-to">To</label><input type="text" id="pf-to" list="tl" autocomplete="off" spellcheck="false" placeholder="e.g. customers">'
    + '<div style="margin-top:8px"><label style="display:flex;gap:6px;align-items:center;color:var(--text)"><input type="checkbox" id="pf-dir" checked> ignore FK direction</label><label style="display:flex;gap:6px;align-items:center;color:var(--text)"><input type="checkbox" id="pf-inf" checked> include inferred and ERD-only links</label><label style="display:flex;gap:6px;align-items:center;color:var(--text)"><input type="checkbox" id="pf-poly"> include polymorphic references</label></div>'
    + '<div style="margin-top:8px;display:flex;gap:6px"><button class="ibtn primary" id="pf-go">Find path</button><button class="ibtn" id="pf-swap">Swap</button></div><div id="pf-out" aria-live="polite"></div>';
  $('#pf-from').value = S.from; $('#pf-to').value = S.to;
  ['pf-from', 'pf-to'].forEach(function (id) { $('#' + id).addEventListener('change', function () { S.from = $('#pf-from').value.trim(); S.to = $('#pf-to').value.trim(); computePath(); syncHash(); }); $('#' + id).addEventListener('keydown', function (e) { if (e.key === 'Enter') { S.from = $('#pf-from').value.trim(); S.to = $('#pf-to').value.trim(); computePath(); syncHash(); } e.stopPropagation(); }); });
  $('#pf-go').addEventListener('click', function () { S.from = $('#pf-from').value.trim(); S.to = $('#pf-to').value.trim(); computePath(); syncHash(); });
  $('#pf-swap').addEventListener('click', function () { var a = $('#pf-from').value; $('#pf-from').value = $('#pf-to').value; $('#pf-to').value = a; S.from = $('#pf-from').value.trim(); S.to = $('#pf-to').value.trim(); computePath(); syncHash(); });
  ['pf-dir', 'pf-inf', 'pf-poly'].forEach(function (id) { $('#' + id).addEventListener('change', function () { S.ignoreDir = $('#pf-dir').checked; S.pathInf = $('#pf-inf').checked; S.pathPoly = $('#pf-poly').checked; computePath(); }); });
}
function computePath() {
  var out = $('#pf-out'); if (!out) return; var a = TI[S.from], b = TI[S.to]; PATHN = null; S.path = null;
  if (a === undefined || b === undefined) { out.innerHTML = '<p class="note">' + (S.from || S.to ? 'Pick two existing table names.' : 'Enter a start and a target table.') + '</p>'; dirty = true; return; }
  var prev = {}, edgeUsed = {}, q = [a], seen = new Set([a]), found = a === b;
  while (q.length && !found) { var cur = q.shift(); var cand = [];
    OUT[cur].forEach(function (ei) { cand.push([ei, EG[ei].b]); }); if (S.ignoreDir) INN[cur].forEach(function (ei) { cand.push([ei, EG[ei].a]); });
    for (var k = 0; k < cand.length; k++) { var ei = cand[k][0], nx = cand[k][1], g = EG[ei]; if (g.cls === 'inf' && !S.pathInf) continue; if (g.cls === 'poly' && !S.pathPoly) continue; if (seen.has(nx)) continue; seen.add(nx); prev[nx] = [cur, ei]; if (nx === b) { found = true; break; } q.push(nx); } }
  if (!found) { out.innerHTML = '<p class="note">No path found with the current options' + (S.ignoreDir ? '' : ' (try ignoring direction)') + '.</p>'; dirty = true; return; }
  var nodes = [b], edges = [], c = b; while (c !== a) { var p = prev[c]; edges.unshift(p[1]); c = p[0]; nodes.unshift(c); }
  PATHN = new Set(nodes); S.path = { nodes: PATHN, edges: new Set(edges) };
  out.innerHTML = '<p><b>' + edges.length + ' hop' + (edges.length === 1 ? '' : 's') + '</b></p><ol class="steps">' + nodes.map(function (n, i) { var li = '<li><a href="#table=' + esc(T[n].n) + '" data-t="' + esc(T[n].n) + '" class="mono">' + esc(T[n].n) + '</a> <span class="note">' + esc(DOM[T[n].d].key) + '</span>'; if (i < edges.length) { var g = EG[edges[i]]; li += '<span class="hop">' + esc(edgeText(g)) + '</span>'; } return li + '</li>'; }).join('') + '</ol>' + (edges.length === 0 ? '<p class="note">Same table.</p>' : '');
  fit(nodes.map(function (n) { return N[n]; }), 90, 370); dirty = true;
}
/* ------------------------------------------------------------------ export */
function exportSVG() {
  var dom = S.view === 'domains', nodes = sceneNodes(), b = bboxOf(nodes), pad = 40, w = b[2] - b[0] + pad * 2, h = b[3] - b[1] + pad * 2, ox = -b[0] + pad, oy = -b[1] + pad, out = [];
  out.push('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + w.toFixed(0) + ' ' + h.toFixed(0) + '" width="' + w.toFixed(0) + '" height="' + h.toFixed(0) + '" font-family="ui-monospace,Menlo,monospace">');
  out.push('<rect width="100%" height="100%" fill="' + COL['--canvas'] + '"/>');
  var list = dom ? DE : EG; list.forEach(function (g, ei) { var cls = dom ? 'fk' : g.cls; if (!dom && (!S.kinds[cls] || Math.min(nodeAlpha(g.a), nodeAlpha(g.b)) <= 0)) return; var A = nodes[g.a], B = nodes[g.b]; if (g.a === g.b) return; var al = dom ? 1 : Math.min(nodeAlpha(g.a), nodeAlpha(g.b)); var st = dom ? { c: COL['--edge'], w: 1.6, d: [] } : styleOf(cls);
    var ge = edgeGeom(A.x + ox, A.y + oy, A.r, B.x + ox, B.y + oy, B.r, g.curv, false); out.push('<path d="M' + ge.sx.toFixed(1) + ' ' + ge.sy.toFixed(1) + (ge.curv ? ' Q' + ge.mx.toFixed(1) + ' ' + ge.my.toFixed(1) + ' ' : ' L') + ge.ex.toFixed(1) + ' ' + ge.ey.toFixed(1) + '" fill="none" stroke="' + st.c + '" stroke-width="' + st.w + '" stroke-opacity="' + (al < 0.5 ? 0.12 : 0.6) + '"' + (st.d.length ? ' stroke-dasharray="' + st.d.join(' ') + '"' : '') + '/>');
    var ux = ge.curv ? (ge.ex - ge.mx) : (ge.ex - ge.sx), uy = ge.curv ? (ge.ey - ge.my) : (ge.ey - ge.sy), l = Math.sqrt(ux * ux + uy * uy) || 1; ux /= l; uy /= l; if (al >= 0.5) out.push('<path d="M' + ge.ex.toFixed(1) + ' ' + ge.ey.toFixed(1) + ' L' + (ge.ex - ux * 7 - uy * 3).toFixed(1) + ' ' + (ge.ey - uy * 7 + ux * 3).toFixed(1) + ' L' + (ge.ex - ux * 7 + uy * 3).toFixed(1) + ' ' + (ge.ey - uy * 7 - ux * 3).toFixed(1) + 'Z" fill="' + st.c + '" fill-opacity="0.7"/>');
    if (dom) out.push('<text x="' + ge.mx.toFixed(1) + '" y="' + ge.my.toFixed(1) + '" font-size="13" text-anchor="middle" fill="' + COL['--label'] + '" stroke="' + COL['--canvas'] + '" stroke-width="4" paint-order="stroke">' + g.c + '</text>'); });
  nodes.forEach(function (n, i) { var a = dom ? 1 : nodeAlpha(i); if (a <= 0) return; var col = dom ? DOM[i].color : nodeColor(i); out.push('<circle cx="' + (n.x + ox).toFixed(1) + '" cy="' + (n.y + oy).toFixed(1) + '" r="' + n.r.toFixed(1) + '" fill="' + col + '" fill-opacity="' + a + '" stroke="' + COL['--canvas'] + '"/>');
    if (dom || DEG[i] >= 8 || i === S.sel || S.labels) out.push('<text x="' + (n.x + ox).toFixed(1) + '" y="' + (n.y + oy + n.r + 11).toFixed(1) + '" font-size="' + (dom ? 14 : 10) + '" text-anchor="middle" fill="' + COL['--label'] + '" fill-opacity="' + Math.max(.4, a) + '" stroke="' + COL['--canvas'] + '" stroke-width="3" paint-order="stroke">' + esc(dom ? DOM[i].key : T[i].n) + '</text>'); });
  out.push('</svg>'); download('draqen-db-' + S.view + '.svg', new Blob([out.join('\n')], { type: 'image/svg+xml' }));
}
function exportPNG() {
  var nodes = sceneNodes(), b = bboxOf(nodes), pad = 40, w = b[2] - b[0] + pad * 2, h = b[3] - b[1] + pad * 2, sc = Math.min(2, 4000 / Math.max(w, h)), c = document.createElement('canvas'); c.width = Math.round(w * sc); c.height = Math.round(h * sc); var x = c.getContext('2d'); x.setTransform(sc, 0, 0, sc, 0, 0);
  drawScene(x, { k: 1, x: -b[0] + pad, y: -b[1] + pad }, w, h, { all: true, labels: false }); c.toBlob(function (bl) { download('draqen-db-' + S.view + '.png', bl); }, 'image/png');
}
function download(name, blob) { var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500); flash('Exported ' + name); }

/* ------------------------------------------------------------------ hash */
var hashLock = false;
function syncHash() { var p = []; if (S.view !== 'graph') p.push('view=' + S.view); if (S.sel !== null) p.push('table=' + encodeURIComponent(T[S.sel].n)); if (S.q) p.push('q=' + encodeURIComponent(S.q));
  if (S.view === 'path' && S.from) { p.push('from=' + encodeURIComponent(S.from)); if (S.to) p.push('to=' + encodeURIComponent(S.to)); } if (S.hood) p.push('hood=' + S.hood); if (S.dom.size < DOM.length) p.push('domain=' + Array.from(S.dom).map(function (i) { return DOM[i].key; }).join(','));
  var h = p.length ? '#' + p.join('&') : ''; if (h !== location.hash) { hashLock = true; try { history.replaceState(null, '', location.pathname + location.search + h); } catch (e) { location.hash = h; } setTimeout(function () { hashLock = false; }, 0); } }
function applyHash() {
  var h = location.hash.replace(/^#/, ''), P = {}; h.split('&').forEach(function (kv) { if (!kv) return; var i = kv.indexOf('='); P[decodeURIComponent(i < 0 ? kv : kv.slice(0, i))] = i < 0 ? '' : decodeURIComponent(kv.slice(i + 1)); });
  if (P.domain) { var ks = P.domain.split(','); S.dom = new Set(DOM.map(function (d, i) { return ks.indexOf(d.key) >= 0 || ks.indexOf(d.num) >= 0 ? i : -1; }).filter(function (i) { return i >= 0; })); if (!S.dom.size) S.dom = new Set(DOM.map(function (_, i) { return i; })); } else S.dom = new Set(DOM.map(function (_, i) { return i; }));
  S.q = P.q || ''; $('#q').value = S.q; $('#qclear').hidden = !S.q; S.from = P.from || ''; S.to = P.to || ''; S.hood = P.hood ? +P.hood : 0;
  buildDomChips(); recomputeFilter(); renderList(); renderResults();
  var v = P.view || 'graph'; if (['graph', 'domains', 'path', 'isolation', 'lifecycle', 'stats'].indexOf(v) < 0) v = 'graph';
  if (P.table && TI[P.table] !== undefined) { S.sel = TI[P.table]; recomputeHood(); openDrawer(S.sel); updateCurrentRow(); } else if (S.sel !== null && !P.table) { S.sel = null; HOOD = null; closeDrawer(); }
  setView(v, true); if (P.table && TI[P.table] !== undefined && v !== 'path' && v !== 'domains') { panTo(S.sel); }
  if (S.hood && HOOD && v === 'graph') fit(Array.from(HOOD).map(function (i) { return N[i]; }), 80);
}

/* ------------------------------------------------------------------ wiring */
document.addEventListener('click', function (e) {
  var t = e.target.closest('[data-t]'); if (t && !t.closest('#results')) { var tn = t.dataset.t; if (TI[tn] !== undefined) { e.preventDefault(); selectTable(tn, true); if (S.view === 'domains') setView('graph'); return; } }
  var r = e.target.closest('#results .res'); if (r) { if (r.dataset.f) { S.facet = { kind: r.dataset.f, value: r.dataset.v }; S.q = ''; $('#q').value = ''; $('#qclear').hidden = true; buildDomChips(); recomputeFilter(); renderList(); renderResults(); flash(facetTables(S.facet).size + ' tables'); } else if (r.dataset.t) { selectTable(r.dataset.t, true, r.dataset.c); } return; }
  var fb = e.target.closest('[data-f]'); if (fb && fb.dataset.v) { S.facet = { kind: fb.dataset.f, value: fb.dataset.v }; buildDomChips(); recomputeFilter(); renderList(); flash('Filtering ' + facetTables(S.facet).size + ' tables'); return; }
  var dchip = e.target.closest('#domchips .chip'); if (dchip) { var di = +dchip.dataset.d; if (S.dom.has(di)) S.dom.delete(di); else S.dom.add(di); if (!S.dom.size) S.dom = new Set(DOM.map(function (_, i) { return i; })); buildDomChips(); recomputeFilter(); renderList(); syncHash(); return; }
  var tchip = e.target.closest('#tagchips .chip'); if (tchip) { var g = tchip.dataset.g; if (S.tags.has(g)) S.tags.delete(g); else S.tags.add(g); buildDomChips(); recomputeFilter(); renderList(); return; }
  if (e.target.closest('#facet [data-x]')) { S.facet = null; buildDomChips(); recomputeFilter(); renderList(); return; }
  if (e.target.closest('[data-close]')) { clearSel(); return; }
  var hd = e.target.closest('[data-hood]'); if (hd) { S.hood = +hd.dataset.hood; recomputeFilter(); $$('[data-hood]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.hood === String(S.hood)); }); if (S.hood && HOOD) fit(Array.from(HOOD).map(function (i) { return N[i]; }), 80); syncHash(); return; }
  var cp = e.target.closest('[data-copy]'); if (cp && S.sel !== null) { var k = cp.dataset.copy; if (k === 'name') copy(T[S.sel].n, 'Copied table name'); else if (k === 'ddl') copy(ddl(S.sel), 'Copied DDL summary'); else if (k === 'mermaid') copy('```mermaid\n' + mermaidOf(S.sel) + '\n```', 'Copied Mermaid snippet'); else copy(location.href, 'Copied permalink'); return; }
  if (e.target.closest('[data-leg]')) { S.legMin = !S.legMin; renderLegend(); return; }
  var lk = e.target.closest('#legend input[data-k]'); if (lk) { S.kinds[lk.dataset.k] = lk.checked; dirty = true; return; }
});
$('#tabs').addEventListener('click', function (e) { var b = e.target.closest('button[data-view]'); if (b) setView(b.dataset.view); });
$('#t-fit').addEventListener('click', function () { fit(); }); $('#t-in').addEventListener('click', function () { zoomAt(1.3, W / 2, H / 2); }); $('#t-out').addEventListener('click', function () { zoomAt(1 / 1.3, W / 2, H / 2); });
$('#t-layout').addEventListener('click', function () { if (S.view === 'domains') { return; } N.forEach(function (n) { n.pin = false; }); layout(300, false); fit(); });
$('#t-labels').addEventListener('click', function (e) { S.labels = !S.labels; e.currentTarget.setAttribute('aria-pressed', S.labels); dirty = true; });
$('#t-hubs').addEventListener('click', function (e) { S.hideHubs = !S.hideHubs; e.currentTarget.setAttribute('aria-pressed', S.hideHubs); dirty = true; });
$('#btn-permalink').addEventListener('click', function () { syncHash(); copy(location.href, 'Permalink copied'); });
$('#btn-svg').addEventListener('click', function () { if (S.view === 'stats') { flash('Switch to a graph view to export'); return; } exportSVG(); });
$('#btn-png').addEventListener('click', function () { if (S.view === 'stats') { flash('Switch to a graph view to export'); return; } exportPNG(); });
$('#btn-help').addEventListener('click', function () { $('#help').classList.add('on'); }); $('#help-close').addEventListener('click', function () { $('#help').classList.remove('on'); });
$('#help').addEventListener('click', function (e) { if (e.target.id === 'help') $('#help').classList.remove('on'); });
$('#menu').addEventListener('click', function () { $('#app').classList.toggle('side-open'); });
function setTheme(th) { S.theme = th; document.documentElement.setAttribute('data-theme', th); try { localStorage.setItem('dq-theme', th); } catch (e) { } readColors(); dirty = true; }
$('#btn-theme').addEventListener('click', function () { setTheme(S.theme === 'dark' ? 'light' : 'dark'); });
var qin = $('#q'); qin.addEventListener('input', function () { S.q = qin.value; $('#qclear').hidden = !S.q; recomputeFilter(); renderList(); renderResults(); syncHash(); });
qin.addEventListener('keydown', function (e) { if (e.key === 'Enter') { var first = $('#results .res'); if (first) first.click(); } else if (e.key === 'ArrowDown') { var f2 = $('#results .res') || $('#list .row'); if (f2) { f2.focus(); e.preventDefault(); } } else if (e.key === 'Escape') { qin.value = ''; qin.dispatchEvent(new Event('input')); } });
$('#qclear').addEventListener('click', function () { qin.value = ''; qin.dispatchEvent(new Event('input')); qin.focus(); });
function moveFocus(e, sel) { var els = $$(sel), i = els.indexOf(document.activeElement); if (i < 0) return; if (e.key === 'ArrowDown') { (els[i + 1] || els[i]).focus(); e.preventDefault(); } else if (e.key === 'ArrowUp') { if (i === 0) qin.focus(); else els[i - 1].focus(); e.preventDefault(); } }
$('#list').addEventListener('keydown', function (e) { moveFocus(e, '#list .row'); }); $('#results').addEventListener('keydown', function (e) { moveFocus(e, '#results .res'); });
document.addEventListener('keydown', function (e) {
  var tag = (e.target.tagName || '').toLowerCase(); var typing = tag === 'input' || tag === 'textarea';
  if (e.key === 'Escape') { if ($('#help').classList.contains('on')) { $('#help').classList.remove('on'); } else if (S.q) { qin.value = ''; qin.dispatchEvent(new Event('input')); } else if (S.sel !== null) clearSel(); return; }
  if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === '/') { e.preventDefault(); qin.focus(); qin.select(); } else if (e.key === '?') $('#help').classList.add('on');
  else { var m = { g: 'graph', d: 'domains', p: 'path', i: 'isolation', l: 'lifecycle', s: 'stats' }[e.key]; if (m) setView(m); } });
window.addEventListener('hashchange', function () { if (!hashLock) applyHash(); });
window.addEventListener('resize', resize); if (window.ResizeObserver) new ResizeObserver(function () { resize(); }).observe($('#main'));

/* ------------------------------------------------------------------ init */
(function init() {
  var th = 'light'; try { th = localStorage.getItem('dq-theme') || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); } catch (e) { } setTheme(th);
  $('#subtitle').textContent = D.meta.tables + ' tables · ' + D.meta.columns + ' columns · ' + EG.filter(function (g) { return g.cls === 'fk' || g.cls === 'tenant'; }).length + ' FKs';
  S.legMin = window.innerWidth < 900; layout(320, false); resize(); fit(); applyHash(); if (!location.hash || S.view === 'graph') { if (S.sel === null) fit(); }
  requestAnimationFrame(frame);
  window.__dq = { S: S, T: T, EG: EG, N: N, V: V, fit: fit, select: selectTable, setView: setView, nodeAlpha: nodeAlpha, ready: true };
})();
})();
