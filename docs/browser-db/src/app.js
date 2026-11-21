(function () {
'use strict';
var S = window.SPEC, MB = 1048576;
var $ = function (s, r) { return (r || document).querySelector(s); };
var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
var human = function (b) { return b >= MB ? (b / MB).toFixed(1) + ' MB' : b >= 1024 ? Math.round(b / 1024) + ' KB' : Math.round(b) + ' B'; };
var fmt = function (n) { return Math.round(n).toLocaleString('en-US'); };
var COLORS = { control: 'var(--c-control)', entities: 'var(--c-entities)', caches: 'var(--c-caches)', outbox: 'var(--c-outbox)', ui: 'var(--c-ui)', memory: 'var(--c-mem)' };
var GROUPS = [['control', 'Control'], ['entities', 'Entities'], ['caches', 'Caches'], ['outbox', 'Outbox and drafts'], ['ui', 'UI state'], ['memory', 'Memory only']];

/* ---------- model (mirrors build.py calc) ---------- */
function calc(inp) {
  var d = Object.assign({}, S.calc_defaults, inp || {}), L = S.limits, rows = [];
  function q(drv, per) {
    if (drv === 'fixed') return per;
    if (drv === 'issues') return d.issues * per;
    if (drv === 'overlay') return d.issues * d.overlay_pct / 100 * per;
    if (drv === 'teams') return d.teams * per;
    if (drv === 'members') return d.members * per;
    return d.projects * per;
  }
  S.stores.forEach(function (s) {
    var m = s.model, drv = m.driver, disk, mem, n;
    if (['fixed', 'issues', 'overlay', 'teams', 'members', 'projects'].indexOf(drv) >= 0) { disk = q(drv, m.per); mem = drv === 'issues' ? d.issues * m.mem : (m.mem || 0); }
    else if (drv === 'details') { n = Math.min(d.issues, d.details_cap); disk = n * (m.per + d.apd * m.att); mem = n * m.mem; }
    else if (drv === 'comments') { n = Math.min(d.issues, d.comment_cap) * Math.min(d.cpi, L.comments_per_issue_cap); disk = n * m.per; mem = n * m.mem; }
    else if (drv === 'mutations') { disk = d.mutations * m.per; mem = d.mutations * m.mem; }
    else if (drv === 'blobs') { disk = d.blob_mb * MB; mem = 0; }
    else if (drv === 'drafts') { disk = d.drafts * m.per + d.doc_drafts * m.doc; mem = d.drafts * m.mem + d.doc_drafts * m.doc; }
    else if (drv === 'tombstones') { disk = d.removals_per_day * L.tombstone_days * m.per; mem = d.removals_per_day * L.tombstone_days * m.mem; }
    else { disk = d.thumbs_mb * MB; mem = 0; }
    if (m.cap_mb != null) disk = Math.min(disk, m.cap_mb * MB);
    if (s.inside) { disk = 0; mem = 0; }
    rows.push({ id: s.id, name: s.name, kind: s.kind, disk: disk, mem: mem });
  });
  S.entity_types.forEach(function (t) { var disk = q(t.driver, t.per); rows.push({ id: 'e_' + t.type, name: 'e_' + t.type, kind: 'store', disk: disk, mem: disk * S.bytes.meta_heap_factor }); });
  var memRows = S.memory_only.map(function (m) {
    var v, drv = m.model.driver;
    if (drv === 'issues_heap') v = d.issues * S.bytes.issue_heap; else if (drv === 'token') v = d.token_index ? d.issues * S.bytes.token_index_heap_unverified : 0; else v = m.model.per;
    return { id: m.id, name: m.name, mem: v };
  });
  var disk = rows.reduce(function (a, r) { return a + r.disk; }, 0);
  var mem = rows.reduce(function (a, r) { return a + r.mem; }, 0) + memRows.reduce(function (a, r) { return a + r.mem; }, 0);
  var cap = rows.filter(function (r) { return r.kind === 'store' && r.id !== 'blobs'; }).reduce(function (a, r) { return a + r.disk; }, 0);
  return { rows: rows, memRows: memRows, disk: disk, mem: mem, capUse: cap, d: d, wire: d.issues * S.bytes.wire_gzip, chunks: Math.ceil(d.issues / L.chunk_rows) };
}
window.__bdb = { calc: calc, spec: S };

/* ---------- store catalogue (core + entity types) ---------- */
var ALL = S.stores.map(function (s) { return Object.assign({}, s); });
S.entity_types.forEach(function (t) {
  ALL.push({ id: 'e_' + t.type, name: 'e_' + t.type, db: 'main', kind: 'store', group: 'entities', key: t.key, indexes: [], agg: true,
    purpose: 'Metadata entity store (' + t.type + '). Per-row records, tier full (always complete).', example: t.ex, model: { driver: t.driver, per: t.per },
    evict: t.type === 'Notification' ? 'Last 200 plus unread; older removed on delta.' : t.type === 'ReviewPr' ? 'My open PRs plus closed in the last 30 days, at most 1,000 (F29). Metadata only: never code, diffs or threads.' : 'Never evicted by the quota policy (small). Replaced by delta and bootstrap; removed rows come as tombstones.',
    sens: t.type === 'Member' ? 'high' : 'medium', src: 'F26 8.3 core adapters', rels: [] });
});
ALL.push.apply(ALL, S.memory_only.map(function (m) { return { id: m.id, name: m.name, db: 'memory', kind: 'memory', group: 'memory', key: '-', indexes: [], purpose: m.note, example: null, model: m.model, evict: 'Not persisted. Rebuilt at hydrate; freed on wipe and tab close.', sens: m.id === 'm_secrets' || m.id === 'm_code' ? 'high' : 'low', src: 'F26 8.5, F29 9.7', rels: [] }; }));
var BYID = {}; ALL.forEach(function (s) { BYID[s.id] = s; });
var AGGID = 'AGG';
var nodeOf = function (id) { return BYID[id] && BYID[id].agg ? AGGID : id; };

/* ---------- theme, tabs ---------- */
var root = document.documentElement;
try { var t = localStorage.getItem('bdb-theme'); if (t) root.setAttribute('data-theme', t); else if (matchMedia('(prefers-color-scheme: dark)').matches) root.setAttribute('data-theme', 'dark'); } catch (e) { /* storage may be blocked */ }
$('#btn-theme').addEventListener('click', function () { var n = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; root.setAttribute('data-theme', n); try { localStorage.setItem('bdb-theme', n); } catch (e) { /* ignore */ } });
var views = ['stores', 'calc', 'evict', 'policy'], built = {};
function show(v) {
  views.forEach(function (x) { var on = x === v; $('#v-' + x).hidden = !on; var b = $('#tab-' + x); b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
  if (!built[v]) { built[v] = true; ({ calc: buildCalc, evict: buildEvict, policy: buildPolicy, stores: function () {} })[v](); }
  if (location.hash.slice(1).split('=')[0] !== 'store' || v !== 'stores') history.replaceState(null, '', '#view=' + v);
  window.__view = v;
}
$('#tabs').addEventListener('click', function (e) { var b = e.target.closest('button[data-view]'); if (b) show(b.dataset.view); });
$('#tabs').addEventListener('keydown', function (e) {
  var i = views.indexOf(window.__view || 'stores'), n = null;
  if (e.key === 'ArrowRight') n = (i + 1) % views.length; else if (e.key === 'ArrowLeft') n = (i + views.length - 1) % views.length; else if (e.key === 'Home') n = 0; else if (e.key === 'End') n = views.length - 1;
  if (n !== null) { e.preventDefault(); show(views[n]); $('#tab-' + views[n]).focus(); }
});

/* ---------- stores view ---------- */
var sel = null;
function listHtml(filter) {
  var f = (filter || '').toLowerCase(), out = '';
  GROUPS.forEach(function (g) {
    var items = ALL.filter(function (s) { return s.group === g[0] && (!f || (s.name + ' ' + s.purpose + ' ' + s.key).toLowerCase().indexOf(f) >= 0); });
    if (!items.length) return;
    out += '<h3>' + g[1] + ' (' + items.length + ')</h3>';
    items.forEach(function (s) { out += '<button type="button" data-id="' + esc(s.id) + '" aria-current="' + (sel === s.id) + '"><span class="dot" style="background:' + COLORS[s.group] + '"></span><code>' + esc(s.name) + '</code></button>'; });
  });
  return out || '<p class="note">No store matches.</p>';
}
function renderList() { $('#list').innerHTML = listHtml($('#q').value); }
$('#q').addEventListener('input', renderList);
$('#list').addEventListener('click', function (e) { var b = e.target.closest('button[data-id]'); if (b) select(b.dataset.id); });
document.addEventListener('keydown', function (e) { if (e.key === '/' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); show('stores'); $('#q').focus(); } });

var NODES = [
  ['device_index', 20, 40], ['registry_generation', 20, 150], ['meta', 20, 260],
  ['e_Issue_seg', 270, 40], ['e_Issue', 270, 150], ['tombstones', 270, 260], [AGGID, 270, 370],
  ['issue_details', 520, 40], ['comment_cache', 520, 150], ['query_cache', 520, 260], ['kv', 520, 370], ['cs_thumbs', 520, 480], ['cs_shell', 520, 545],
  ['mutations', 770, 40], ['drafts', 770, 150], ['blobs', 770, 260]
];
var NW = 210, NH = 56, POS = {};
NODES.forEach(function (n) { POS[n[0]] = { x: n[1], y: n[2] }; });
function drawGraph() {
  var svg = $('#graph'), h = '';
  [['Control', 20], ['Entities', 270], ['Caches', 520], ['Outbox and drafts', 770]].forEach(function (c) { h += '<text class="col" x="' + c[1] + '" y="22">' + c[0] + '</text>'; });
  var edges = [], seen = {};
  ALL.forEach(function (s) { (s.rels || []).forEach(function (r) { var a = nodeOf(r[0]), b = nodeOf(r[1]), k = a + '>' + b; if (a !== b && POS[a] && POS[b] && !seen[k]) { seen[k] = 1; edges.push([a, b, r[2]]); } }); });
  edges.forEach(function (e) {
    var A = POS[e[0]], B = POS[e[1]], ax, ay, bx, by, p;
    if (Math.abs(A.x - B.x) < 5) { ax = A.x + NW; ay = A.y + NH / 2; bx = B.x + NW; by = B.y + NH / 2; var o = 38; p = 'M' + ax + ',' + ay + ' C' + (ax + o) + ',' + ay + ' ' + (bx + o) + ',' + by + ' ' + bx + ',' + by; }
    else if (A.x < B.x) { ax = A.x + NW; ay = A.y + NH / 2; bx = B.x; by = B.y + NH / 2; p = 'M' + ax + ',' + ay + ' C' + (ax + 30) + ',' + ay + ' ' + (bx - 30) + ',' + by + ' ' + bx + ',' + by; }
    else { ax = A.x; ay = A.y + NH / 2; bx = B.x + NW; by = B.y + NH / 2; p = 'M' + ax + ',' + ay + ' C' + (ax - 30) + ',' + ay + ' ' + (bx + 30) + ',' + by + ' ' + bx + ',' + by; }
    h += '<path class="edge" data-a="' + e[0] + '" data-b="' + e[1] + '" d="' + p + '"><title>' + esc(e[0] + ' to ' + e[1] + ': ' + e[2]) + '</title></path>';
  });
  NODES.forEach(function (n) {
    var s = n[0] === AGGID ? { id: AGGID, name: 'e_<Type> x' + S.entity_types.length, group: 'entities', sub: 'metadata stores, per-row' } : BYID[n[0]];
    var sub = s.sub || ((s.kind === 'cache-storage' ? 'Cache Storage' : s.kind === 'meta-key' ? 'meta key' : 'key: ' + s.key.split(' ')[0].slice(0, 22)));
    h += '<g class="node" tabindex="0" role="button" aria-pressed="false" data-id="' + esc(n[0]) + '"><rect x="' + n[1] + '" y="' + n[2] + '" width="' + NW + '" height="' + NH + '" rx="9" style="stroke:' + COLORS[s.group] + '"/><text x="' + (n[1] + 12) + '" y="' + (n[2] + 24) + '">' + esc(s.name) + '</text><text class="sub" x="' + (n[1] + 12) + '" y="' + (n[2] + 42) + '">' + esc(sub) + '</text></g>';
  });
  svg.innerHTML = h;
  $('#legend').innerHTML = GROUPS.map(function (g) { return '<span><span class="dot" style="background:' + COLORS[g[0]] + ';display:inline-block"></span> ' + g[1] + '</span>'; }).join('') + '<span>Arrow: references or overlays</span>';
}
$('#graph').addEventListener('click', function (e) { var n = e.target.closest('.node'); if (n) select(n.dataset.id === AGGID ? 'e_Team' : n.dataset.id); });
$('#graph').addEventListener('keydown', function (e) {
  var n = e.target.closest && e.target.closest('.node'); if (!n) return;
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(n.dataset.id === AGGID ? 'e_Team' : n.dataset.id); }
  var nodes = Array.prototype.slice.call(document.querySelectorAll('#graph .node')), i = nodes.indexOf(n), j = null;
  if (e.key === 'ArrowDown' || e.key === 'ArrowRight') j = (i + 1) % nodes.length; else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') j = (i + nodes.length - 1) % nodes.length;
  if (j !== null) { e.preventDefault(); nodes[j].focus(); }
});
function select(id) {
  var s = BYID[id]; if (!s) return; sel = id;
  history.replaceState(null, '', '#store=' + encodeURIComponent(id));
  renderList();
  var nid = nodeOf(id);
  document.querySelectorAll('#graph .node').forEach(function (n) { n.setAttribute('aria-pressed', n.dataset.id === nid); });
  document.querySelectorAll('#graph .edge').forEach(function (p) { p.classList.toggle('hot', p.dataset.a === nid || p.dataset.b === nid); });
  var c = calc(), row = c.rows.filter(function (r) { return r.id === id; })[0] || c.memRows.filter(function (r) { return r.id === id; })[0];
  var links = (s.rels || []).map(function (r) { var o = r[0] === id ? r[1] : r[0]; return '<button type="button" class="linkbtn" data-go="' + esc(o) + '" title="' + esc(r[2]) + '">' + esc(r[2]) + ': ' + esc(o) + '</button>'; }).join('');
  ALL.forEach(function (o) { (o.rels || []).forEach(function (r) { if (r[1] === id && r[0] !== id && BYID[r[0]] && (s.rels || []).every(function (q) { return q[0] !== r[0] && q[1] !== r[0]; })) links += '<button type="button" class="linkbtn" data-go="' + esc(r[0]) + '" title="' + esc(r[2]) + '">' + esc(r[2]) + ': ' + esc(r[0]) + '</button>'; }); });
  var dbName = { main: 'draqen:&lt;ws&gt;:&lt;user&gt;:g&lt;N&gt;', registry: 'draqen:&lt;ws&gt;:&lt;user&gt;:registry', index: 'draqen:_index', cache: 'Cache Storage', memory: 'memory only' }[s.db];
  var h = '<h2>' + esc(s.name) + '</h2><p><span class="chip">' + (s.kind === 'memory' ? 'memory only' : s.kind) + '</span>' + (s.measured ? '<span class="chip ok">measured (S7)</span>' : s.kind === 'memory' ? '' : '<span class="chip warn">estimate</span>') +
    '<span class="chip ' + (s.sens === 'high' ? 'bad' : s.sens === 'medium' ? 'warn' : 'ok') + '">sensitivity ' + esc(s.sens) + '</span></p><p>' + esc(s.purpose) + '</p><dl><dt>Database</dt><dd><code>' + dbName + '</code></dd><dt>Key</dt><dd><code>' + esc(s.key) + '</code></dd><dt>Indexes</dt><dd>' + (s.indexes.length ? s.indexes.map(function (i) { return '<code>' + esc(i) + '</code>'; }).join(', ') : 'none persisted') + '</dd>' +
    '<dt>Size now</dt><dd>' + (row ? (row.disk != null ? 'disk ' + human(row.disk) + ', ' : '') + 'heap ' + human(row.mem) + ' at ' + fmt(c.d.issues) + ' issues (calculator defaults)' : '-') + '</dd>' +
    '<dt>Eviction</dt><dd>' + esc(s.evict) + '</dd><dt>Wipe</dt><dd>' + (s.kind === 'memory' ? 'freed with the worker' : s.id === 'cs_shell' ? 'kept on sign-out (no user data)' : 'deleted on sign-out, user change, membership removal') + '</dd><dt>Source</dt><dd>' + esc(s.src) + '</dd></dl>';
  if (s.example) h += '<h4>Record example</h4><pre tabindex="0" aria-label="Record example">' + esc(JSON.stringify(s.example, null, 2)) + '</pre>';
  if (links) h += '<h4>Related</h4><p>' + links + '</p>';
  $('#detail').innerHTML = h;
}
$('#detail').addEventListener('click', function (e) { var b = e.target.closest('[data-go]'); if (b) { select(b.dataset.go); $('#detail').focus(); } });

var SCALE = '<div class="gauge-scale" aria-hidden="true"><span style="left:0">0</span><span style="left:70%">70</span><span style="left:85%">85</span><span style="left:95%">95</span><span style="left:100%">100</span></div>';
/* ---------- size calculator ---------- */
var QUOTAS = [[100, '100 MB (tiny: constrained device or host app already uses most of it)'], [1024, '1 GB'], [2048, '2 GB'], [10240, '10 GB'], [61440, '60 GB (Chrome on a 100 GB disk, 60%)']];
var FIELDS = [
  ['issues', 'Issues in local scope', 1000, 100000, 1000, 'Capped by sync.max_issues (50,000 default, 100,000 ceiling).'],
  ['cpi', 'Comments per issue (cached issues)', 0, 100, 1, 'Only the most recently opened issues keep comments (300 default).'],
  ['apd', 'Attachment metadata per issue', 0, 20, 0.1, 'Names and sizes stored in issue_details, not the files.'],
  ['teams', 'Teams the user belongs to', 1, 60, 1, 'Drives statuses, workflows, labels, cycles, views.'],
  ['members', 'Workspace members', 10, 5000, 10, 'Minimal profiles for pickers and avatars.'],
  ['projects', 'Projects', 0, 500, 1, ''],
  ['details_cap', 'issue_details entries (LRU)', 0, 500, 10, 'F26 default 500; 100 under pressure.'],
  ['comment_cap', 'Issues with cached comments', 0, 1000, 10, 'comment_cache LRU (proposal).'],
  ['overlay_pct', 'Delta overlay (% of rows)', 0, 10, 1, 'Compacted into segments above 10%.'],
  ['mutations', 'Queued mutations', 0, 500, 1, ''],
  ['drafts', 'Issue and comment drafts', 0, 100, 1, ''],
  ['doc_drafts', 'Document drafts (about 120 KB each)', 0, 20, 1, ''],
  ['blob_mb', 'Queued offline attachments (MB)', 0, 200, 5, 'Own 200 MB cap, outside the entity cap.'],
  ['thumbs_mb', 'Thumbnails in Cache Storage (MB)', 0, 50, 1, 'Capped at 50 MB.'],
  ['removals_per_day', 'Removed or revoked ids per day', 0, 20000, 100, 'Tombstones live 35 days.']
];
var calcState = Object.assign({}, S.calc_defaults, { quotaMb: 2048, otherMb: 50 });
function buildCalc() {
  var v = $('#v-calc'), f = '';
  FIELDS.forEach(function (x) { f += '<div class="field"><label for="c-' + x[0] + '">' + x[1] + '</label><input type="number" id="c-' + x[0] + '" data-k="' + x[0] + '" min="' + x[2] + '" max="' + x[3] + '" step="' + x[4] + '" value="' + calcState[x[0]] + '">' + (x[0] === 'issues' ? '<input type="range" aria-label="Issues slider" data-k="issues" min="0" max="100000" step="1000" value="' + calcState.issues + '">' : '') + (x[5] ? '<span class="help">' + x[5] + '</span>' : '') + '</div>'; });
  f += '<div class="field"><label for="c-quota">Origin quota (storage.estimate)</label><select id="c-quota" data-k="quotaMb">' + QUOTAS.map(function (q) { return '<option value="' + q[0] + '"' + (q[0] === calcState.quotaMb ? ' selected' : '') + '>' + q[1] + '</option>'; }).join('') + '</select></div>';
  f += '<div class="field"><label for="c-other">Other data in the origin (MB)</label><input type="number" id="c-other" data-k="otherMb" min="0" max="100000" step="10" value="' + calcState.otherMb + '"><span class="help">Embedded mode shares the origin with the host app.</span></div>';
  f += '<div class="field"><label for="c-token">Include search token index (UNVERIFIED +60 B/row)</label><input type="checkbox" id="c-token" data-k="token_index"' + (calcState.token_index ? ' checked' : '') + '></div>';
  v.innerHTML = '<div class="grid2"><div class="card"><h2>Inputs</h2>' + f + '<button class="ibtn" id="c-reset" type="button">Reset to defaults</button></div><div id="c-out"></div></div>';
  v.addEventListener('input', function (e) {
    var el = e.target, k = el.dataset.k; if (!k) return;
    calcState[k] = el.type === 'checkbox' ? el.checked : Number(el.value);
    if (k === 'issues') v.querySelectorAll('[data-k=issues]').forEach(function (o) { if (o !== el) o.value = calcState.issues; });
    renderCalc();
  });
  $('#c-reset').addEventListener('click', function () { calcState = Object.assign({}, S.calc_defaults, { quotaMb: 2048, otherMb: 50 }); built.calc = false; buildCalc(); built.calc = true; });
  renderCalc();
}
function usageAt(n, st) { return calc(Object.assign({}, st, { issues: n })).disk + st.otherMb * MB; }
function triggerIssues(frac, st) {
  var target = frac * st.quotaMb * MB;
  if (usageAt(0, st) >= target) return 'already above at 0 issues';
  var cap = S.limits.max_issues.desktop_max;
  if (usageAt(cap, st) < target) return 'never (stays below at ' + fmt(cap) + ' issues)';
  var lo = 0, hi = cap; while (hi - lo > 100) { var mid = (lo + hi) >> 1; if (usageAt(mid, st) >= target) hi = mid; else lo = mid; }
  return 'at about ' + fmt(hi) + ' issues';
}
function renderCalc() {
  var st = calcState, c = calc(st), L = S.limits, quota = st.quotaMb * MB, used = c.disk + st.otherMb * MB, pct = used / quota * 100;
  var state = pct >= 98 ? ['server-only / memory mode', 'bad'] : pct >= L.quota_pct.shrink ? ['shrink scope (step 5-6)', 'bad'] : pct >= L.quota_pct.evict ? ['evict (steps 2-4)', 'warn'] : pct >= L.quota_pct.warn ? ['trim caches (step 1)', 'warn'] : ['ok', 'ok'];
  var soft = L.soft_cap_mb.desktop * MB, capPct = c.capUse / soft * 100;
  var rows = c.rows.filter(function (r) { return r.disk > 0 || r.mem > 0; }).sort(function (a, b) { return b.disk - a.disk; });
  var max = rows.length ? rows[0].disk || 1 : 1;
  var t = '<table><thead><tr><th>Store</th><th class="num">Disk</th><th></th><th class="num">Heap</th></tr></thead><tbody>';
  rows.slice(0, 18).forEach(function (r) { t += '<tr><td><code>' + esc(r.name) + '</code></td><td class="num">' + human(r.disk) + '</td><td><div class="bar"><i style="width:' + Math.round(r.disk / max * 100) + '%"></i></div></td><td class="num">' + human(r.mem) + '</td></tr>'; });
  var rest = rows.slice(18); if (rest.length) t += '<tr><td>' + rest.length + ' other stores</td><td class="num">' + human(rest.reduce(function (a, r) { return a + r.disk; }, 0)) + '</td><td></td><td class="num">' + human(rest.reduce(function (a, r) { return a + r.mem; }, 0)) + '</td></tr>';
  c.memRows.forEach(function (r) { t += '<tr><td><em>memory only:</em> ' + esc(r.name) + '</td><td class="num">-</td><td></td><td class="num">' + human(r.mem) + '</td></tr>'; });
  t += '</tbody></table>';
  var out = '<div class="card"><h2>Result</h2><div class="totals" id="c-totals"><div><span>Total disk</span><b id="o-disk">' + human(c.disk) + '</b></div><div><span>Heap (worker + main)</span><b id="o-mem">' + human(c.mem) + '</b></div><div><span>Bootstrap wire (gzip)</span><b>' + human(c.wire) + '</b></div><div><span>Segment chunks</span><b>' + c.chunks + '</b></div></div>' +
    '<p><b>Origin quota use:</b> <span id="o-pct">' + pct.toFixed(2) + '</span> % of ' + human(quota) + ' &rarr; state <span class="state ' + state[1] + '" id="o-state">' + state[0] + '</span></p>' +
    '<div class="gauge" role="img" aria-label="Origin quota used ' + pct.toFixed(1) + ' percent"><i style="width:' + Math.min(100, pct) + '%"></i><b style="left:70%"></b><b style="left:85%"></b><b style="left:95%"></b><span>' + pct.toFixed(1) + ' %</span></div>'+SCALE+'' +
    '<p style="margin-top:10px"><b>Own soft cap</b> (entity and cache stores, blobs excluded): ' + human(c.capUse) + ' of ' + L.soft_cap_mb.desktop + ' MB = ' + capPct.toFixed(1) + ' %' + (capPct >= 100 ? ' <span class="state bad">over cap: evict now</span>' : capPct >= L.soft_cap_warn_pct ? ' <span class="state warn">warning (80 %)</span>' : ' <span class="state ok">ok</span>') + '</p>' +
    '<div class="gauge" role="img" aria-label="Soft cap used ' + capPct.toFixed(1) + ' percent" style="background:linear-gradient(90deg,rgba(21,128,61,.22) 0 80%,rgba(185,28,28,.3) 80% 100%)"><i style="width:' + Math.min(100, capPct) + '%"></i><span>' + capPct.toFixed(1) + ' %</span></div></div>' +
    '<div class="card"><h2>Where the thresholds trigger (with these inputs)</h2><table><tbody>' +
    [['70 % quota: trim caches', 0.70], ['85 % quota: evict closed issues', 0.85], ['95 % quota: shrink scope', 0.95]].map(function (x) { return '<tr><td>' + x[0] + '</td><td>' + triggerIssues(x[1], st) + '</td></tr>'; }).join('') +
    '<tr><td>Own soft cap warning (' + (L.soft_cap_mb.desktop * 0.8) + ' MB)</td><td>' + (c.capUse >= soft * 0.8 ? 'reached' : 'not reached at ' + fmt(st.issues) + ' issues (needs about ' + fmt(Math.ceil((soft * 0.8 - (c.capUse - st.issues * S.bytes.issue_seg_disk)) / S.bytes.issue_seg_disk)) + ' issues)') + '</td></tr></tbody></table><p class="note">Issue rows are only 183 B on disk, so on a normal quota the thresholds are reached by other data first. They matter on small quotas (first row of the quota list), shared host origins and low-disk devices.</p></div>' +
    '<div class="card"><h2>Per store</h2><div class="tbl">' + t + '</div></div>';
  $('#c-out').innerHTML = out;
}

/* ---------- eviction simulator ---------- */
var evState = { issues: 50000, openPct: 45, usedPct: 92, quotaMb: 100, otherSet: false, closedOldPct: 60 };
function buildEvict() {
  var v = $('#v-evict');
  v.innerHTML = '<div class="grid2"><div class="card"><h2>Scenario</h2>' +
    '<div class="field"><label for="e-issues">Issues in local scope</label><input type="number" id="e-issues" data-k="issues" min="1000" max="100000" step="1000" value="' + evState.issues + '"></div>' +
    '<div class="field"><label for="e-open">Open issues (%)</label><input type="number" id="e-open" data-k="openPct" min="0" max="100" value="' + evState.openPct + '"><input type="range" aria-label="Open share slider" data-k="openPct" min="0" max="100" value="' + evState.openPct + '"></div>' +
    '<div class="field"><label for="e-old">Closed older than 30 days (% of closed)</label><input type="number" id="e-old" data-k="closedOldPct" min="0" max="100" value="' + evState.closedOldPct + '"></div>' +
    '<div class="field"><label for="e-quota">Origin quota</label><select id="e-quota" data-k="quotaMb">' + QUOTAS.slice(0, 3).map(function (q) { return '<option value="' + q[0] + '"' + (q[0] === evState.quotaMb ? ' selected' : '') + '>' + q[1] + '</option>'; }).join('') + '</select></div>' +
    '<div class="field"><label for="e-used">Used quota (%)</label><input type="number" id="e-used" data-k="usedPct" min="0" max="100" step="1" value="' + evState.usedPct + '"><input type="range" aria-label="Used quota slider" data-k="usedPct" min="0" max="100" value="' + evState.usedPct + '"><span class="help">Everything in the origin, including data that is not ours.</span></div>' +
    '<p class="note">Never evicted: rows with pending mutations or drafts, opened issues, T1 (assigned, created, subscribed) and T2 (favourites, recents). Open mix: T1 4 %, T2 1 %, T3 25 %, T4 70 % of open issues.</p></div><div id="e-out"></div></div>';
  v.addEventListener('input', function (e) { var el = e.target, k = el.dataset.k; if (!k) return; evState[k] = Number(el.value); v.querySelectorAll('[data-k="' + k + '"]').forEach(function (o) { if (o !== el) o.value = evState[k]; }); renderEvict(); });
  renderEvict();
}
function simulate(st) {
  var L = S.limits, N = st.issues, open = Math.round(N * st.openPct / 100), closed = N - open, oldClosed = Math.round(closed * st.closedOldPct / 100);
  var c = calc({ issues: N }), quota = st.quotaMb * MB, used = st.usedPct / 100 * quota, perRow = S.bytes.issue_seg_disk + (S.calc_defaults.overlay_pct / 100) * S.bytes.issue_row_disk;
  var T1 = Math.round(open * 0.04), T2 = Math.round(open * 0.01), T3 = Math.round(open * 0.25), T4 = open - T1 - T2 - T3;
  var byId = {}; c.rows.forEach(function (r) { byId[r.id] = r.disk; });
  var state, target;
  var p = st.usedPct;
  if (p >= 98) { state = ['server-only or memory mode', 'bad']; target = 0.65; } else if (p >= L.quota_pct.shrink) { state = ['shrink scope', 'bad']; target = 0.65; } else if (p >= L.quota_pct.evict) { state = ['evict', 'warn']; target = 0.75; } else if (p >= L.quota_pct.warn) { state = ['trim caches', 'warn']; target = 0.65; } else { state = ['ok, nothing to do', 'ok']; target = 1; }
  var need = Math.max(0, used - target * quota), steps = [], freed = 0, remaining = { cl_old: oldClosed, cl: closed - oldClosed, t4: T4, t3: T3 };
  var maxStep = p >= L.quota_pct.shrink ? 7 : p >= L.quota_pct.evict ? 4 : p >= L.quota_pct.warn ? 1 : 0;
  function add(n, name, bytes, rows) { var take = Math.min(bytes, Math.max(0, need - freed)); if (maxStep >= n && need > freed) { freed += take; steps.push({ n: n, name: name, rows: rows == null ? null : Math.round(rows * (bytes ? take / bytes : 0)), bytes: take, full: take >= bytes }); } else steps.push({ n: n, name: name, rows: 0, bytes: 0, full: false, skipped: true }); }
  add(1, 'Caches (query_cache, thumbnails)', byId.query_cache + byId.cs_thumbs, null);
  add(2, 'comment_cache and issue_details to 100', byId.comment_cache + Math.max(0, byId.issue_details * 0.8), null);
  add(3, 'Closed older than 30 days', oldClosed * perRow, oldClosed);
  add(4, 'Closed, least recently opened', (closed - oldClosed) * perRow, closed - oldClosed);
  add(5, 'Open T4, least recently opened', T4 * perRow, T4);
  add(6, 'Open T3, least recently opened', T3 * perRow, T3);
  var after = used - freed, rem = N - steps.reduce(function (a, s) { return a + (s.n >= 3 && s.rows ? s.rows : 0); }, 0);
  var stuck = need > freed + 1;
  if (stuck && maxStep >= 7) add(7, 'Server-only mode (stop entity writes)', 0, null);
  return { state: state, target: target, need: need, freed: freed, after: after, afterPct: after / quota * 100, steps: steps, rows: rem, never: T1 + T2, total: N, open: open, closed: closed, ours: c.disk, usedBytes: used, stuck: stuck, quota: quota };
}
function renderEvict() {
  var r = simulate(evState), warn = r.ours > r.usedBytes ? '<p class="state warn">Used quota is below our own data size (' + human(r.ours) + '): raise it, or the other data in the origin would be negative.</p>' : '';
  var t = '<table><thead><tr><th>Step</th><th>What</th><th class="num">Rows</th><th class="num">Freed</th></tr></thead><tbody>';
  r.steps.forEach(function (s) { t += '<tr' + (s.skipped ? ' style="color:var(--muted)"' : '') + '><td>' + s.n + '</td><td>' + esc(s.name) + (s.skipped ? ' <span class="note">(not reached)</span>' : '') + '</td><td class="num">' + (s.rows == null ? '-' : fmt(s.rows)) + '</td><td class="num">' + human(s.bytes) + '</td></tr>'; });
  t += '</tbody></table>';
  $('#e-out').innerHTML = '<div class="card"><h2>Result</h2><p>State: <span class="state ' + r.state[1] + '" id="e-state">' + r.state[0] + '</span></p><div class="gauge" role="img" aria-label="Used quota ' + evState.usedPct + ' percent"><i style="width:' + evState.usedPct + '%"></i><b style="left:70%"></b><b style="left:85%"></b><b style="left:95%"></b><span>' + evState.usedPct + ' % of ' + human(r.quota) + '</span></div>'+SCALE+'' + warn +
    '<div class="totals" style="margin-top:10px"><div><span>To free (to reach ' + Math.round(r.target * 100) + ' %)</span><b id="e-need">' + human(r.need) + '</b></div><div><span>Freed</span><b id="e-freed">' + human(r.freed) + '</b></div><div><span>Usage after</span><b id="e-after">' + r.afterPct.toFixed(1) + ' %</b></div><div><span>Issues kept</span><b id="e-rows">' + fmt(r.rows) + ' / ' + fmt(r.total) + '</b></div></div>' +
    (r.stuck && r.need > 0 ? '<p class="state bad">Eviction cannot reach the target: the rest of the usage is not ours (host data) or protected rows. Next write that fails with QuotaExceededError switches to memory-only mode.</p>' : r.need > 0 ? '<p class="state ok">Target reached.</p>' : '') +
    '<div class="tbl">' + t + '</div><p class="note">Protected rows (never evicted): about ' + fmt(r.never) + ' plus pending and drafted ones. Open ' + fmt(r.open) + ', closed ' + fmt(r.closed) + '.</p></div>';
}

/* ---------- policy view ---------- */
function mdTable(h, rows) { return '<div class="tbl"><table><thead><tr>' + h.map(function (x) { return '<th>' + x + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div>'; }
function buildPolicy() {
  var L = S.limits;
  $('#v-policy').innerHTML =
    '<div class="card"><h2>Limits</h2>' + mdTable(['Limit', 'Desktop', 'Mobile', 'Customer'], [
      ['max_issues', fmt(L.max_issues.desktop) + ' (ceiling ' + fmt(L.max_issues.desktop_max) + ')', fmt(L.max_issues.mobile), fmt(L.max_issues.customer)], ['scope_days', L.scope_days.desktop, L.scope_days.mobile, L.scope_days.customer],
      ['own soft cap (MB)', L.soft_cap_mb.desktop + ', warn at ' + L.soft_cap_warn_pct + '%', L.soft_cap_mb.mobile, L.soft_cap_mb.customer], ['quota thresholds (%)', L.quota_pct.warn + ' / ' + L.quota_pct.evict + ' / ' + L.quota_pct.shrink, 'same', 'same'],
      ['bootstrap chunk', L.chunk_rows + ' rows, ' + L.chunk_parallel + ' parallel', '500', '500'], ['tombstone retention', L.tombstone_days + ' days', 'same', 'same'], ['reserved write headroom', L.reserve_mb + ' MB', 'same', 'same']]) + '</div>' +
    '<div class="card"><h2>Eviction ladder</h2>' + mdTable(['Step', 'Name', 'What', 'Starts at'], S.eviction.order.map(function (e) { return [e.step, e.name, e.what, e.at]; })) + '<p class="note">Never evicted: ' + S.eviction.never.map(esc).join('; ') + '.</p></div>' +
    '<div class="card"><h2>Admin settings</h2>' + mdTable(['Key', 'Default', 'Scope', 'Effect'], S.settings.map(function (s) { return [s.key, s.default, s.scope, s.effect]; })) + '</div>' +
    '<div class="card"><h2>Failure matrix</h2>' + mdTable(['Case', 'Detected by', 'Result'], S.failures.map(function (f) { return [f.case, f.detect, f.result]; })) + '</div>' +
    '<div class="card"><h2>Telemetry</h2>' + mdTable(['Counter', 'Type', 'Emitted', 'Dimensions'], S.telemetry.map(function (t) { return [t.name, t.type, t.when, t.dims]; })) + '</div>' +
    '<div class="card"><h2>Decisions needed</h2>' + mdTable(['ID', 'Question', 'Default'], S.decisions.map(function (d) { return [d.id, d.q, d.default]; })) + '</div>';
}

/* ---------- boot ---------- */
drawGraph(); renderList();
var h = location.hash.slice(1), m = h.match(/^store=(.+)$/), vm = h.match(/^view=(\w+)$/);
if (vm && views.indexOf(vm[1]) >= 0) show(vm[1]);
select(m && BYID[decodeURIComponent(m[1])] ? decodeURIComponent(m[1]) : 'e_Issue_seg');
window.__bdb.ready = true;
})();
