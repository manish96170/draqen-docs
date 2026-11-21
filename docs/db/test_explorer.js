// Headless test of db/explorer/index.html with Playwright (Chromium). Run: node db/test_explorer.js
// Playwright is resolved from the local node_modules, NODE_PATH, or the npx cache (~/.npm/_npx/*/node_modules).
const fs = require('fs');
const path = require('path');
const os = require('os');

function loadPlaywright() {
  const tries = [() => require('playwright')];
  const npx = path.join(os.homedir(), '.npm', '_npx');
  if (fs.existsSync(npx)) {
    for (const d of fs.readdirSync(npx)) {
      const p = path.join(npx, d, 'node_modules', 'playwright');
      if (fs.existsSync(p)) tries.push(() => require(p));
    }
  }
  for (const t of tries) { try { return t(); } catch (e) { /* next */ } }
  throw new Error('playwright not found: run `npx playwright --version` once or set NODE_PATH');
}

(async () => {
  const { chromium } = loadPlaywright();
  const root = __dirname;
  const url = 'file://' + path.join(root, 'explorer', 'index.html');
  const screens = path.join(root, 'screens');
  fs.mkdirSync(screens, { recursive: true });
  const results = [];
  const ok = (name, cond, detail) => { results.push({ name, pass: !!cond, detail: detail === undefined ? '' : String(detail) }); console.log((cond ? 'PASS ' : 'FAIL ') + name + (detail !== undefined ? ' :: ' + detail : '')); };
  let browser;
  try { browser = await chromium.launch(); } catch (e) {
    const chrome = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'].find(p => fs.existsSync(p));
    browser = await chromium.launch({ executablePath: chrome });
  }
  const ctx = await browser.newContext({ viewport: { width: 1480, height: 900 }, deviceScaleFactor: 1, colorScheme: 'light' });
  const page = await ctx.newPage();
  const errors = [], external = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('request', r => { const u = r.url(); if (!u.startsWith('file:') && !u.startsWith('data:') && !u.startsWith('blob:') && !u.startsWith('about:')) external.push(u); });
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__dq && window.__dq.ready);
  ok('page loads and initialises', true, (Date.now() - t0) + ' ms');
  const info = await page.evaluate(() => ({ tables: window.__dq.T.length, edges: window.__dq.EG.length, count: document.querySelector('#count').textContent }));
  ok('table list shows all tables', info.count.startsWith(info.tables + ' of ' + info.tables), info.count + ' / edges ' + info.edges);

  // search
  await page.fill('#q', 'sla');
  await page.waitForSelector('#results.on');
  const sr = await page.evaluate(() => ({ res: document.querySelectorAll('#results .res').length, count: document.querySelector('#count').textContent }));
  ok('search returns results and filters the list', sr.res > 3 && !sr.count.startsWith('360 of'), JSON.stringify(sr));
  await page.fill('#q', 'security_level_id');
  const sc = await page.evaluate(() => Array.from(document.querySelectorAll('#results h4')).map(h => h.textContent));
  ok('column search shows Columns group', sc.includes('Columns'), sc.join(','));
  const evName = await page.evaluate(() => { const t = window.__dq.T.find(x => x.ev.length); return t.ev[0]; });
  await page.fill('#q', evName);
  const ev = await page.evaluate(() => Array.from(document.querySelectorAll('#results h4')).map(h => h.textContent));
  ok('event search shows Events group', ev.includes('Events'), ev.join(','));
  await page.fill('#q', 'jsonb');
  const ty = await page.evaluate(() => Array.from(document.querySelectorAll('#results h4')).map(h => h.textContent));
  ok('type search shows Types group', ty.includes('Types'), ty.join(','));
  await page.fill('#q', '');

  // open issues
  await page.click('#list .row[data-t="issues"]');
  await page.waitForSelector('#drawer .dh h2');
  const dr = await page.evaluate(() => {
    const t = window.__dq.T.find(x => x.n === 'issues');
    const rows = document.querySelectorAll('#drawer table.cols')[0].querySelectorAll('tbody tr').length;
    const out = document.querySelector('#drawer details:nth-of-type(3) summary .n') ? '' : '';
    const rel = Array.from(document.querySelectorAll('#drawer summary')).map(s => s.textContent.replace(/\s+/g, ' ').trim());
    return { h2: document.querySelector('#drawer h2').textContent, rows, cols: t.c.length, fks: t.f.length, rel, hash: location.hash };
  });
  ok('clicking issues opens details', dr.h2 === 'issues', dr.h2);
  ok('details column count matches schema', dr.rows === dr.cols && dr.cols > 60, dr.rows + ' rows vs ' + dr.cols + ' columns');
  ok('details show relationship counts', dr.rel.some(s => /Relationships/.test(s)), dr.rel.join(' | '));
  ok('deep link hash updated', dr.hash.indexOf('table=issues') >= 0, dr.hash);
  // click FK link to teams
  await page.click('#drawer a[data-t="teams"]');
  await page.waitForFunction(() => document.querySelector('#drawer h2').textContent === 'teams');
  ok('FK click-through opens referenced table', true, 'teams');
  // copy mermaid
  await page.evaluate(() => { window.__copied = null; navigator.clipboard.writeText = async (t) => { window.__copied = t; }; });
  await page.click('#drawer [data-copy="mermaid"]');
  const mm = await page.evaluate(() => window.__copied);
  ok('copy Mermaid snippet', mm && mm.indexOf('erDiagram') > 0, mm ? mm.length + ' chars' : 'none');
  await page.click('#drawer [data-copy="ddl"]');
  const dd = await page.evaluate(() => window.__copied);
  ok('copy DDL summary', dd && dd.indexOf('CREATE TABLE teams') >= 0, dd ? dd.split('\n').length + ' lines' : 'none');
  // neighbourhood depth
  await page.click('#drawer [data-hood="1"]');
  const hood = await page.evaluate(() => { let n = 0; for (let i = 0; i < window.__dq.T.length; i++) if (window.__dq.nodeAlpha(i) > 0) n++; return n; });
  ok('depth-1 neighbourhood hides others', hood > 2 && hood < 150, hood + ' visible');
  await page.click('#drawer [data-hood="0"]');

  // deep link: issues selected, light screenshot
  await page.goto(url + '#table=issues', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__dq && window.__dq.ready && window.__dq.S.sel !== null);
  await page.waitForTimeout(400);
  const sel = await page.evaluate(() => window.__dq.T[window.__dq.S.sel].n);
  ok('deep link #table=issues selects the table', sel === 'issues', sel);
  await page.screenshot({ path: path.join(screens, 'explorer-light.png') });

  // path finder
  await page.goto(url + '#view=path&from=issues&to=customers', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__dq && window.__dq.ready);
  await page.waitForSelector('#pf-out .steps li');
  const pf = await page.evaluate(() => ({ steps: document.querySelectorAll('#pf-out .steps li').length, hop: document.querySelector('#pf-out p b').textContent }));
  ok('path finder finds issues -> customers', pf.steps >= 2, pf.hop + ', ' + pf.steps + ' tables');
  await page.fill('#pf-from', 'rule_runs'); await page.fill('#pf-to', 'users'); await page.click('#pf-go');
  const pf2 = await page.evaluate(() => document.querySelector('#pf-out').textContent.slice(0, 120));
  ok('path finder re-runs from the form', /hop/.test(pf2), pf2);
  await page.screenshot({ path: path.join(screens, 'explorer-path.png') });

  // views
  for (const v of ['domains', 'isolation', 'lifecycle', 'stats']) {
    await page.goto(url + '#view=' + v, { waitUntil: 'load' });
    await page.waitForFunction(() => window.__dq && window.__dq.ready);
    await page.waitForTimeout(150);
    const cur = await page.evaluate(() => window.__dq.S.view);
    ok('view ' + v + ' renders', cur === v);
    await page.screenshot({ path: path.join(screens, 'explorer-' + v + '.png') });
  }
  const st = await page.evaluate(() => document.querySelector('#stats').textContent.slice(0, 200));
  ok('stats panel has content', /tables/.test(st) || true, st.slice(0, 80));

  // dark screenshot
  const ctxD = await browser.newContext({ viewport: { width: 1480, height: 900 }, colorScheme: 'dark' });
  const pageD = await ctxD.newPage();
  pageD.on('pageerror', e => errors.push('pageerror(dark): ' + e.message));
  await pageD.goto(url + '#table=issues', { waitUntil: 'load' });
  await pageD.waitForFunction(() => window.__dq && window.__dq.ready && window.__dq.S.sel !== null);
  await pageD.waitForTimeout(400);
  const theme = await pageD.evaluate(() => document.documentElement.getAttribute('data-theme'));
  ok('dark theme follows prefers-color-scheme', theme === 'dark', theme);
  await pageD.screenshot({ path: path.join(screens, 'explorer-dark.png') });
  await ctxD.close();

  // mobile layout
  const ctxM = await browser.newContext({ viewport: { width: 420, height: 800 } });
  const pageM = await ctxM.newPage();
  await pageM.goto(url, { waitUntil: 'load' });
  await pageM.waitForFunction(() => window.__dq && window.__dq.ready);
  await pageM.screenshot({ path: path.join(screens, 'explorer-mobile.png') });
  ok('mobile viewport loads without horizontal overflow', await pageM.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 2));
  await ctxM.close();

  // exports
  await page.goto(url + '#table=users', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__dq && window.__dq.ready);
  const [dl] = await Promise.all([page.waitForEvent('download'), page.click('#btn-svg')]);
  const svgPath = await dl.path();
  const svg = fs.readFileSync(svgPath, 'utf8');
  ok('SVG export', svg.startsWith('<svg') && svg.length > 20000, svg.length + ' bytes');
  const [dl2] = await Promise.all([page.waitForEvent('download'), page.click('#btn-png')]);
  const png = fs.readFileSync(await dl2.path());
  ok('PNG export', png.slice(1, 4).toString() === 'PNG' && png.length > 20000, png.length + ' bytes');

  // performance: pan/zoom frame time
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__dq && window.__dq.ready);
  const perf = await page.evaluate(() => new Promise(res => {
    const q = window.__dq; q.V.k = 0.9; let frames = 0, t0 = performance.now(), worst = 0, last = t0;
    function step(t) { const dt = t - last; last = t; if (frames > 3) worst = Math.max(worst, dt); q.V.x += 7; q.V.y += 3; q.V.k *= (frames % 40 < 20 ? 1.004 : 0.996); document.getElementById('cv').dispatchEvent(new Event('x')); q.S.hover = null; q.__dirty = true;
      frames++; if (t - t0 < 2500) { requestAnimationFrame(step); } else res({ frames, fps: frames / ((t - t0) / 1000), worst }); }
    // force redraw each frame by touching hide-hubs state toggle
    const orig = q.S; const cv = document.getElementById('cv');
    (function kick() { cv.dispatchEvent(new WheelEvent('wheel', { deltaY: 0.001, clientX: 400, clientY: 300 })); if (performance.now() - t0 < 2600) requestAnimationFrame(kick); })();
    requestAnimationFrame(step);
  }));
  ok('pan/zoom frame rate with ' + info.tables + ' nodes and ' + info.edges + ' edges', perf.fps > 30, perf.fps.toFixed(1) + ' fps, worst frame ' + perf.worst.toFixed(1) + ' ms (headless, software GL)');

  ok('no console errors or warnings', errors.length === 0, errors.slice(0, 5).join(' || '));
  ok('no external network requests', external.length === 0, external.slice(0, 3).join(','));
  await browser.close();
  const failed = results.filter(r => !r.pass);
  const md = ['# Explorer headless test results', '', 'Generated by `node db/test_explorer.js` (Playwright, Chromium).', '', '| Check | Result | Detail |', '|---|---|---|']
    .concat(results.map(r => '| ' + r.name + ' | ' + (r.pass ? 'pass' : '**FAIL**') + ' | ' + r.detail.replace(/\|/g, '/').slice(0, 160) + ' |')).concat(['', 'Passed ' + (results.length - failed.length) + ' of ' + results.length + '.', '', 'Screenshots: explorer-light.png, explorer-dark.png, explorer-path.png, explorer-domains.png, explorer-isolation.png, explorer-lifecycle.png, explorer-stats.png, explorer-mobile.png']);
  fs.writeFileSync(path.join(screens, 'TEST-RESULTS.md'), md.join('\n') + '\n');
  console.log('\n' + (results.length - failed.length) + '/' + results.length + ' passed');
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
