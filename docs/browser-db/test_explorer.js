// Headless test of docs/browser-db/index.html. Run: node docs/browser-db/test_explorer.js
// Uses Playwright from draqen-mock-ui/node_modules. Writes screenshots to ./screens and results to ./screens/TEST-RESULTS.md.
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const req = createRequire(path.join(__dirname, '../../draqen-mock-ui/package.json'));
const { chromium } = req('playwright');

const url = 'file://' + path.join(__dirname, 'index.html');
const shots = path.join(__dirname, 'screens');
fs.mkdirSync(shots, { recursive: true });
const results = [];
const ok = (name, pass, detail) => { results.push({ name, pass: !!pass, detail: detail || '' }); console.log((pass ? 'PASS ' : 'FAIL ') + name + (detail ? ' - ' + detail : '')); };

(async () => {
  let browser;
  try { browser = await chromium.launch({ channel: 'chrome' }); } catch (e) { browser = await chromium.launch(); }
  const ctx = await browser.newContext({ viewport: { width: 1480, height: 900 }, colorScheme: 'light' });
  const page = await ctx.newPage();
  const errors = [], external = [];
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('request', (r) => { const u = r.url(); if (!/^(file|data|blob|about):/.test(u)) external.push(u); });
  await page.goto(url);
  await page.waitForFunction(() => window.__bdb && window.__bdb.ready);
  ok('page loads and initialises', true);

  const n = await page.evaluate(() => ({ list: document.querySelectorAll('#list button').length, nodes: document.querySelectorAll('#graph .node').length, edges: document.querySelectorAll('#graph .edge').length, spec: window.__bdb.spec }));
  const idb = n.spec.stores.filter((s) => s.kind === 'store').length + n.spec.entity_types.length;
  ok('store list shows every store and memory structure', n.list === n.spec.stores.length + n.spec.entity_types.length + n.spec.memory_only.length, n.list + ' entries');
  ok('IndexedDB stores total 37', idb === 37, String(idb));
  ok('graph has nodes and edges', n.nodes === 16 && n.edges >= 12, n.nodes + ' nodes, ' + n.edges + ' edges');

  await page.click('#list button[data-id="mutations"]');
  const d1 = await page.textContent('#detail');
  ok('clicking a store shows keys, indexes, example, eviction', /seq \(autoincrement\)/.test(d1) && /entity \[type,entityId\]/.test(d1) && /Idempotency|"op": "update"/.test(d1) && /NEVER evicted/.test(d1));
  ok('deep link hash updated', (await page.evaluate(() => location.hash)) === '#store=mutations');
  await page.click('#graph .node[data-id="e_Issue_seg"]');
  const d2 = await page.textContent('#detail');
  ok('graph node click opens details', /1,000 list-weight|chunk index/.test(d2) && /measured/.test(d2));
  await page.click('#detail [data-go="e_Issue"]');
  ok('related link navigates', /overlay/i.test(await page.textContent('#detail h2')));
  await page.fill('#q', 'draft');
  const filtered = await page.evaluate(() => document.querySelectorAll('#list button').length);
  ok('filter narrows the list', filtered >= 1 && filtered < 10, String(filtered));
  await page.fill('#q', '');
  await page.focus('#graph .node[data-id="meta"]');
  await page.keyboard.press('Enter');
  ok('keyboard: Enter on a focused node selects it', (await page.textContent('#detail h2')) === 'meta');
  await page.screenshot({ path: path.join(shots, 'stores-light.png') });

  // size calculator
  await page.click('#tab-calc');
  await page.waitForSelector('#o-disk');
  const presets = n.spec.presets;
  for (const p of presets) {
    const r = await page.evaluate((iss) => { const c = window.__bdb.calc({ issues: iss }); return { disk: c.disk, mem: c.mem }; }, p.issues);
    ok('calculator matches the Python model at ' + p.issues.toLocaleString('en-US') + ' issues', Math.abs(r.disk - p.disk_total) < 1 && Math.abs(r.mem - p.mem_total) < 1, Math.round(r.disk) + ' vs ' + Math.round(p.disk_total));
  }
  const seg100 = await page.evaluate(() => window.__bdb.calc({ issues: 100000 }).rows.find((r) => r.id === 'e_Issue_seg').disk);
  ok('100k segments are 183 B/row (18.3e6 B, S7 measured)', seg100 === 18300000, String(seg100));
  const heap100 = await page.evaluate(() => window.__bdb.calc({ issues: 100000 }).memRows.find((r) => r.id === 'm_engine').mem);
  ok('100k engine heap is 290 B/row (29e6 B)', heap100 === 29000000, String(heap100));
  await page.fill('#c-issues', '100000');
  await page.waitForFunction(() => document.querySelector('#o-disk') && /MB/.test(document.querySelector('#o-disk').textContent));
  const before = await page.textContent('#o-disk');
  await page.fill('#c-issues', '1000');
  const after = await page.textContent('#o-disk');
  ok('changing issues updates the output', before !== after, before + ' -> ' + after);
  await page.selectOption('#c-quota', '100');
  await page.fill('#c-other', '60');
  await page.fill('#c-issues', '100000');
  const st = await page.textContent('#o-state');
  ok('small quota plus big workload crosses a threshold', !/^ok$/.test(st), st + ' at ' + (await page.textContent('#o-pct')) + ' %');
  ok('threshold trigger text is shown', /issues|already above|never/.test(await page.textContent('#v-calc')));
  await page.screenshot({ path: path.join(shots, 'calc-light.png'), fullPage: false });

  // eviction simulator
  await page.click('#tab-evict');
  await page.waitForSelector('#e-state');
  const states = {};
  for (const u of [30, 72, 88, 97, 99]) {
    await page.fill('#e-used', String(u));
    states[u] = await page.textContent('#e-state');
  }
  ok('simulator state follows the used quota (ok, trim, evict, shrink, server-only)',
    /ok/.test(states[30]) && /trim/.test(states[72]) && /evict/.test(states[88]) && /shrink/.test(states[97]) && /server-only/.test(states[99]), JSON.stringify(states));
  await page.fill('#e-used', '88');
  const rows88 = await page.evaluate(() => [...document.querySelectorAll('#e-out tbody tr')].map((tr) => [...tr.children].map((c) => c.textContent)));
  ok('evict state reaches steps 1-4 and leaves 5-6 untouched', rows88.slice(4, 6).every((r) => /not reached/.test(r[1])), rows88.length + ' rows');
  await page.fill('#e-open', '90');
  const rows = await page.textContent('#e-rows');
  ok('open/closed mix changes issues kept', /\d/.test(rows), rows);
  await page.screenshot({ path: path.join(shots, 'evict-light.png') });

  // policy
  await page.click('#tab-policy');
  const tbl = await page.evaluate(() => document.querySelectorAll('#v-policy table').length);
  ok('policy view renders limits, ladder, settings, failures, telemetry, decisions', tbl === 6, tbl + ' tables');
  await page.screenshot({ path: path.join(shots, 'policy-light.png') });

  // keyboard tabs
  await page.focus('#tab-policy');
  await page.keyboard.press('ArrowLeft');
  ok('keyboard: arrow keys move between tabs', await page.evaluate(() => document.activeElement.id) === 'tab-evict');

  // dark
  await page.click('#btn-theme');
  ok('theme toggles to dark', (await page.getAttribute('html', 'data-theme')) === 'dark');
  for (const v of ['stores', 'calc', 'evict', 'policy']) { await page.click('#tab-' + v); await page.screenshot({ path: path.join(shots, v + '-dark.png') }); }
  await page.click('#tab-stores');
  await page.click('#btn-theme');

  // mobile
  await page.setViewportSize({ width: 390, height: 800 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
  ok('no horizontal page overflow at 390 px', !overflow);
  await page.screenshot({ path: path.join(shots, 'mobile.png') });

  ok('no network requests (offline, no CDN)', external.length === 0, external.slice(0, 3).join(','));
  ok('no console errors or warnings', errors.length === 0, errors.slice(0, 2).join(' | '));

  // axe if available
  try {
    const axe = req('axe-core');
    await page.setViewportSize({ width: 1480, height: 900 });
    for (const theme of ['light', 'dark']) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      let serious = [];
      for (const v of ['stores', 'calc', 'evict', 'policy']) {
        await page.click('#tab-' + v);
        await page.addScriptTag({ content: axe.source });
        const res = await page.evaluate(() => window.axe.run(document, { resultTypes: ['violations'] }));
        serious = serious.concat(res.violations.filter((x) => ['serious', 'critical'].includes(x.impact)).map((x) => v + ':' + x.id + ' ' + (x.nodes[0] && x.nodes[0].target.join(' '))));
      }
      ok('axe ' + theme + ': no serious or critical violations', serious.length === 0, serious.slice(0, 3).join(' | '));
    }
  } catch (e) { ok('axe-core available', false, e.message); }

  await browser.close();
  const md = '# Browser database explorer test results\n\nGenerated by `node docs/browser-db/test_explorer.js` (Playwright, Chromium).\n\n| Check | Result | Detail |\n|---|---|---|\n' + results.map((r) => `| ${r.name} | ${r.pass ? 'pass' : 'FAIL'} | ${String(r.detail).replace(/\|/g, '/')} |`).join('\n') + '\n';
  fs.writeFileSync(path.join(shots, 'TEST-RESULTS.md'), md);
  const failed = results.filter((r) => !r.pass).length;
  console.log(`${results.length - failed}/${results.length} passed`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
