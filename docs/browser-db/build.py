#!/usr/bin/env python3
"""Build everything for the browser database docs from spec.json (single source).

  python3 build.py            write docs/browser-db/index.html and refresh the GEN blocks in
                              docs/browser-database.md and docs/diagrams/A13-browser-database.md
  python3 build.py --check    exit 1 if any generated output is out of date (no writes)
  python3 build.py --mermaid  also validate the Mermaid blocks of A13 with diagrams/render.sh --check

Python 3 standard library only. The size model lives twice (here and in src/app.js); the Playwright test
(test_explorer.js) compares both on the presets stored in spec['presets'].
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(HERE)
MB = 1048576


def load():
    return json.load(open(os.path.join(HERE, 'spec.json'), encoding='utf-8'))


def calc(spec, inp):
    """Return rows [{id, name, kind, disk, mem}] and totals. Mirrors src/app.js calc()."""
    d = dict(spec['calc_defaults'])
    d.update(inp or {})
    lim = spec['limits']
    rows = []

    def driver_qty(drv, per, extra=None):
        if drv == 'fixed':
            return per
        if drv == 'issues':
            return d['issues'] * per
        if drv == 'overlay':
            return d['issues'] * d['overlay_pct'] / 100.0 * per
        if drv == 'teams':
            return d['teams'] * per
        if drv == 'members':
            return d['members'] * per
        if drv == 'projects':
            return d['projects'] * per
        raise KeyError(drv)

    for s in spec['stores']:
        m = s['model']
        drv, per = m['driver'], m['per']
        if drv in ('fixed', 'issues', 'overlay', 'teams', 'members', 'projects'):
            disk = driver_qty(drv, per)
            mem = d['issues'] * m['mem'] if drv == 'issues' else m.get('mem', 0)
        elif drv == 'details':
            n = min(d['issues'], d['details_cap'])
            disk = n * (per + d['apd'] * m['att'])
            mem = n * m['mem']
        elif drv == 'comments':
            n = min(d['issues'], d['comment_cap'])
            c = n * min(d['cpi'], lim['comments_per_issue_cap'])
            disk = c * per
            mem = c * m['mem']
        elif drv == 'mutations':
            disk = d['mutations'] * per
            mem = d['mutations'] * m['mem']
        elif drv == 'blobs':
            disk = d['blob_mb'] * MB
            mem = 0
        elif drv == 'drafts':
            disk = d['drafts'] * per + d['doc_drafts'] * m['doc']
            mem = d['drafts'] * m['mem'] + d['doc_drafts'] * m['doc']
        elif drv == 'tombstones':
            disk = d['removals_per_day'] * lim['tombstone_days'] * per
            mem = d['removals_per_day'] * lim['tombstone_days'] * m['mem']
        elif drv == 'thumbs':
            disk = d['thumbs_mb'] * MB
            mem = 0
        else:
            raise KeyError(drv)
        if m.get('cap_mb') is not None:
            disk = min(disk, m['cap_mb'] * MB)
        if s.get('inside'):
            # meta keys are part of the meta record: counted in `meta` (kept listed for the table)
            rows.append({'id': s['id'], 'name': s['name'], 'kind': s['kind'], 'disk': 0, 'mem': 0, 'inside': s['inside']})
        else:
            rows.append({'id': s['id'], 'name': s['name'], 'kind': s['kind'], 'disk': disk, 'mem': mem})
    for t in spec['entity_types']:
        disk = driver_qty(t['driver'], t['per'])
        rows.append({'id': 'e_' + t['type'], 'name': 'e_' + t['type'], 'kind': 'store', 'disk': disk, 'mem': disk * spec['bytes']['meta_heap_factor']})
    disk_total = sum(r['disk'] for r in rows)
    mem_rows = []
    for mo in spec['memory_only']:
        drv = mo['model']['driver']
        if drv == 'issues_heap':
            v = d['issues'] * spec['bytes']['issue_heap']
        elif drv == 'token':
            v = d['issues'] * spec['bytes']['token_index_heap_unverified'] if d['token_index'] else 0
        else:
            v = mo['model']['per']
        mem_rows.append({'id': mo['id'], 'name': mo['name'], 'mem': v})
    mem_total = sum(r['mem'] for r in rows) + sum(r['mem'] for r in mem_rows)
    return {'rows': rows, 'mem_rows': mem_rows, 'disk_total': disk_total, 'mem_total': mem_total, 'inputs': d}


def mb(x, n=1):
    return f'{x / MB:.{n}f}'


def human(b):
    if b >= MB:
        return f'{b / MB:.1f} MB'
    if b >= 1024:
        return f'{b / 1024:.0f} KB'
    return f'{int(b)} B'


def esc(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def projections(spec):
    out = []
    for n in (1000, 2000, 10000, 30000, 50000, 100000):
        r = calc(spec, {'issues': n})
        seg = n * spec['bytes']['issue_seg_disk']
        eng = n * spec['bytes']['issue_heap']
        out.append({'issues': n, 'seg_disk': seg, 'engine_heap': eng, 'wire_gzip': n * spec['bytes']['wire_gzip'],
                    'disk_total': r['disk_total'], 'mem_total': r['mem_total'], 'chunks': -(-n // spec['limits']['chunk_rows'])})
    return out


def table(headers, rows):
    s = '| ' + ' | '.join(headers) + ' |\n|' + '|'.join(['---'] * len(headers)) + '|\n'
    for r in rows:
        s += '| ' + ' | '.join(esc(c) for c in r) + ' |\n'
    return s


def gen_blocks(spec):
    b = {}
    core = [s for s in spec['stores'] if s['kind'] != 'meta-key']
    b['stores'] = table(['Store', 'DB / area', 'Key', 'Indexes', 'Holds'],
                        [[f"`{s['name']}`", s['db'] if s['kind'] != 'cache-storage' else 'Cache Storage', f"`{s['key']}`", ', '.join(f'`{i}`' for i in s['indexes']) or 'none', s['purpose']] for s in core])
    b['metakeys'] = table(['Key in `meta`', 'Content', 'Example'],
                          [[f"`{s['name']}`", s['purpose'], '`' + json.dumps(s['example'], separators=(',', ':'))[:150] + '`'] for s in spec['stores'] if s['kind'] == 'meta-key'])
    b['entity_types'] = table(['Store', 'Key', 'Grows with', 'Bytes per unit (estimate)', 'Example (shortened)'],
                              [[f"`e_{t['type']}`", f"`{t['key']}`", t['driver'], str(t['per']), '`' + json.dumps(t['ex'], separators=(',', ':'))[:110] + '`'] for t in spec['entity_types']])
    b['examples'] = ''
    for s in core:
        if s['kind'] == 'cache-storage':
            continue
        b['examples'] += f"**`{s['name']}`**\n```json\n{json.dumps(s['example'], indent=2)}\n```\n"
    base = calc(spec, {})
    rows = [r for r in base['rows'] if r['disk'] > 0 or r['mem'] > 0]
    rows.sort(key=lambda r: -r['disk'])
    b['size_default'] = table(['Store', 'Disk', 'Heap'], [[f"`{r['name']}`", human(r['disk']), human(r['mem'])] for r in rows[:12]] +
                              [['all other stores', human(sum(r['disk'] for r in rows[12:])), human(sum(r['mem'] for r in rows[12:]))],
                               ['memory-only structures', '-', human(sum(m['mem'] for m in base['mem_rows']))],
                               ['**Total (50,000 issues, 12 teams, 300 members)**', f"**{human(base['disk_total'])}**", f"**{human(base['mem_total'])}**"]])
    pr = projections(spec)
    b['projections'] = table(['Issues', 'Segment records (disk, measured 183 B/row)', 'All stores, default workload (disk)', 'Engine heap (worker, measured 290 B/row)', 'Heap incl. metadata and caches', 'Bootstrap wire (gzip)', 'Chunks'],
                             [[f"{p['issues']:,}", human(p['seg_disk']), human(p['disk_total']), human(p['engine_heap']), human(p['mem_total']), human(p['wire_gzip']), str(p['chunks'])] for p in pr])
    L = spec['limits']
    b['limits'] = table(['Limit', 'Desktop', 'Mobile', 'Customer member', 'Source'],
                        [['`max_issues`', f"{L['max_issues']['desktop']:,} (ceiling {L['max_issues']['desktop_max']:,})", f"{L['max_issues']['mobile']:,}", f"{L['max_issues']['customer']:,}", 'ADR-012 item 9, S7'],
                         ['`scope_days`', str(L['scope_days']['desktop']), str(L['scope_days']['mobile']), str(L['scope_days']['customer']), 'F26 8.8'],
                         ['Own soft cap (entity and cache stores)', f"{L['soft_cap_mb']['desktop']} MB, warn at {L['soft_cap_warn_pct']}%", f"{L['soft_cap_mb']['mobile']} MB", f"{L['soft_cap_mb']['customer']} MB", 'F26 8.8'],
                         ['Origin quota thresholds (`storage.estimate`)', f"{L['quota_pct']['warn']} / {L['quota_pct']['evict']} / {L['quota_pct']['shrink']} %", 'same', 'same', 'this doc'],
                         ['Bootstrap chunk', f"{L['chunk_rows']:,} rows, {L['chunk_parallel']} parallel", '500', '500', 'F26 8.8, S7'],
                         ['Overlay compaction', f"when overlay > {L['overlay_compact_pct']}% of rows", 'same', 'same', 'F26 8.2.5'],
                         ['`issue_details`', f"{L['details_cap']} entries LRU", '200', '100', 'F26 8.2.1'],
                         ['`comment_cache`', f"{L['comment_issue_cap']} issues x {L['comments_per_issue_cap']} comments", '100 issues', 'off', 'this doc'],
                         ['`blobs`', f"{L['blob_file_mb']} MB each, {L['blob_total_mb']} MB total", '25 / 50 MB', '10 / 25 MB', 'F26 8.2.1'],
                         ['Thumbnails (Cache Storage)', f"{L['thumbs_mb']} MB", '25 MB', 'off', 'this doc'],
                         ['`query_cache`', f"{L['query_cache_entries']} entries, TTL 24 h", '100', '50', 'F26 8.2.1'],
                         ['Overflow cache (memory)', f"{L['overflow_rows']:,} rows", '2,000', '500', 'F26 8.5.6'],
                         ['Tombstone retention', f"{L['tombstone_days']} days", 'same', 'same', 'F26 RULE-17'],
                         ['Pressure horizon for closed issues', f"{L['evict_closed_days']} days (`sync.evict_closed_days`)", 'same', 'same', 'this doc'],
                         ['Reserved write headroom', f"{L['reserve_mb']} MB for mutations and drafts", 'same', 'same', 'this doc']])
    b['ladder'] = table(['Step', 'Name', 'What goes', 'Starts at'], [[str(e['step']), e['name'], e['what'], e['at']] for e in spec['eviction']['order']])
    b['never'] = '\n'.join(f'- {x}' for x in spec['eviction']['never'])
    b['settings'] = table(['Key', 'Type', 'Default', 'Scope', 'Effect', 'Source'], [[f"`{s['key']}`", s['type'], s['default'], s['scope'], s['effect'], s['src']] for s in spec['settings']])
    b['telemetry'] = table(['Counter', 'Type', 'Emitted', 'Dimensions'], [[f"`{t['name']}`", t['type'], t['when'], t['dims']] for t in spec['telemetry']])
    b['failures'] = table(['Case', 'Detected by', 'Result'], [[f['case'], f['detect'], f['result']] for f in spec['failures']])
    b['decisions'] = table(['ID', 'Question', 'Options', 'Default', 'Why'], [[d['id'], d['q'], d['options'], d['default'], d['why']] for d in spec['decisions']])
    b['conflicts'] = table(['ID', 'Conflict', 'Before (F26)', 'ADR value (resolved)', 'Files changed'], [[c['id'], c['conflict'], c['before'], c['resolved'], c['files']] for c in spec['conflicts']])
    b['memory_only'] = table(['Structure', 'Size at default workload', 'Notes'],
                             [[m['name'], human(next(x['mem'] for x in base['mem_rows'] if x['id'] == m['id'])), m['note']] for m in spec['memory_only']])
    nidb = len([s for s in core if s['kind'] == 'store'])
    b['counts'] = f"**{nidb + len(spec['entity_types'])} IndexedDB object stores** in 3 databases ({nidb} core stores below plus {len(spec['entity_types'])} metadata stores `e_<Type>`) and **{len(core) - nidb} Cache Storage caches**."
    return b


def store_count(spec):
    idb = [s for s in spec['stores'] if s['kind'] == 'store']
    return len(idb) + len(spec['entity_types']), len([s for s in spec['stores'] if s['kind'] == 'cache-storage'])


def replace_blocks(path, blocks, only):
    if not os.path.exists(path):
        return None
    txt = open(path, encoding='utf-8').read()
    for name in only:
        pat = re.compile(r'(<!-- GEN:%s -->\n)(.*?)(<!-- /GEN:%s -->)' % (re.escape(name), re.escape(name)), re.S)
        if not pat.search(txt):
            raise SystemExit(f'{os.path.basename(path)}: missing marker GEN:{name}')
        txt = pat.sub(lambda m: m.group(1) + blocks[name].rstrip('\n') + '\n' + m.group(3), txt)
    return txt


def build_html(spec):
    src = os.path.join(HERE, 'src')
    tpl = open(os.path.join(src, 'template.html'), encoding='utf-8').read()
    css = open(os.path.join(src, 'app.css'), encoding='utf-8').read()
    js = open(os.path.join(src, 'app.js'), encoding='utf-8').read()
    spec = dict(spec)
    spec['projections'] = projections(spec)
    spec['presets'] = [{'issues': n, 'disk_total': calc(spec, {'issues': n})['disk_total'], 'mem_total': calc(spec, {'issues': n})['mem_total']} for n in (1000, 2000, 10000, 30000, 50000, 100000)]
    data = json.dumps(spec, separators=(',', ':')).replace('</', '<\\/')
    return tpl.replace('/*__CSS__*/', css).replace('/*__JS__*/', js).replace('/*__SPEC__*/', 'window.SPEC=' + data + ';')


DOC_BLOCKS = ['counts', 'stores', 'metakeys', 'entity_types', 'examples', 'size_default', 'projections', 'memory_only', 'limits', 'ladder', 'never', 'settings', 'telemetry', 'failures', 'decisions', 'conflicts']
A13_BLOCKS = ['projections', 'ladder']


def main():
    check = '--check' in sys.argv
    spec = load()
    blocks = gen_blocks(spec)
    outputs = {
        os.path.join(HERE, 'index.html'): build_html(spec),
    }
    for path, names in ((os.path.join(DOCS, 'browser-database.md'), DOC_BLOCKS), (os.path.join(DOCS, 'diagrams', 'A13-browser-database.md'), A13_BLOCKS)):
        t = replace_blocks(path, blocks, names)
        if t is not None:
            outputs[path] = t
    stale = []
    for path, text in outputs.items():
        cur = open(path, encoding='utf-8').read() if os.path.exists(path) else None
        if cur != text:
            stale.append(os.path.relpath(path, DOCS))
            if not check:
                open(path, 'w', encoding='utf-8').write(text)
    idb, cs = store_count(spec)
    print(f'browser-db: {idb} IndexedDB stores (+{cs} Cache Storage caches), {len(spec["decisions"])} decisions, {len(spec["conflicts"])} conflicts; ' + ('stale: ' + ', '.join(stale) if stale else 'up to date') + ('' if not stale or not check else ' (run build.py)'))
    if check and stale:
        return 1
    if '--mermaid' in sys.argv:
        r = subprocess.run(['bash', os.path.join(DOCS, 'diagrams', 'render.sh'), '--check', 'A13-browser-database.md'])
        return r.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
