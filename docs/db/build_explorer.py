#!/usr/bin/env python3
"""Build db/explorer/index.html: one standalone, offline HTML file (inline JSON, CSS, JS, no CDN).

Reads db/schema.json and db/explorer-src/{template.html,app.css,app.js}. Python 3 stdlib only.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'explorer-src')
OUT = os.path.join(HERE, 'explorer')

COLORS = ['#2563eb', '#16a34a', '#d97706', '#9333ea', '#dc2626', '#0891b2']


def cut(s, n):
    s = ' '.join((s or '').split())
    return s if len(s) <= n else s[:n - 1] + '…'


def compact(sc):
    doms = sc['meta']['domains']
    didx = {d['key']: i for i, d in enumerate(doms)}
    tables = []
    for t in sc['tables']:
        uk1 = {u['columns'][0] for u in t['unique'] if len(u['columns']) == 1 and not u['predicate']}
        cols = []
        for c in t['columns']:
            fl = (1 if c['is_pk'] else 0) | (2 if c['is_fk'] else 0) | (4 if c['name'] in uk1 else 0) | (8 if c.get('fk_inferred') else 0) | (16 if c.get('type_inferred') else 0)
            nl = -1 if c['nullable'] is None else (1 if c['nullable'] else 0)
            cols.append([c['name'], c['type'], nl, cut(c['default'], 50), cut(c['notes'], 240), fl, c['ref_table'], c['ref_column']])
        jb = []
        for j in t['jsonb']:
            docs = [[cut(d.get('heading'), 90), cut(d.get('text'), 420), (d.get('example') or '')[:900]] for d in j.get('docs', [])[:3]]
            jb.append([j['column'], cut(j.get('notes') or j.get('inline') or '', 260), j.get('version'), docs])
        tables.append({
            'n': t['name'], 'd': didx[t['domain']], 's': t['scope'], 'g': t['tags'], 'p': cut(t['purpose'], 380),
            'ro': 1 if t['ref_only'] else 0, 'ow': didx.get(t.get('owner'), didx[t['domain']]),
            'c': cols, 'pk': t['pk'], 'pi': 1 if t.get('pk_inferred') else 0,
            'uq': [[u['columns'], u['predicate']] for u in t['unique'][:20]],
            'ck': [cut(x, 200) for x in t['checks'][:14]],
            'f': [[f['columns'], f['target'], f['ref_columns'], f.get('on_delete'), f['kind'], 1 if f.get('inferred') else 0] for f in t['fks']],
            'ix': [[i.get('name'), i['columns'], i.get('predicate'), 1 if i['unique'] else 0, i.get('method'), cut(i.get('purpose'), 130)] for i in t['indexes'][:45]],
            'ev': t['events'][:40], 'at': t['atoms'][:40],
            'rl': [t['rls'].get('mode'), cut(t['rls'].get('note'), 260)],
            'pt': [cut(x, 260) for x in t['partitioning'][:2]], 'rt': [cut(x, 260) for x in t['retention'][:2]],
            'jb': jb, 'po': [[p['type_column'], p['id_column'], p['targets']] for p in t['polymorphic']],
            'src': [t['source']['file'], t['source']['line'], t['source']['anchor'], t['source'].get('section'), cut(t['source']['heading'], 80)],
            'fl': t['flags'], 'tr': t.get('tier') or '',
        })
    edges = []
    for e in sc['edges']:
        edges.append({'a': e['from'], 'b': e['to'], 'k': e['kind'], 'i': 1 if e.get('inferred') else 0,
                      'c': [c for c in e['columns'] if c != 'workspace_id'] or e['columns'] or [e.get('label') or 'fk'],
                      'r': [c for c in (e.get('ref_columns') or []) if c != 'workspace_id'],
                      'nu': 1 if e.get('nullable') else 0, 'o2o': 1 if e.get('one_to_one') else 0, 's': e.get('source'),
                      'od': e.get('on_delete'), 'lb': cut(e.get('label'), 40)})
    return {
        'meta': {'generated': sc['meta']['generated'], 'tables': sc['meta']['tables'], 'columns': sc['meta']['columns'], 'indexes': sc['meta']['indexes']},
        'domains': [{'num': d['num'], 'key': d['key'], 'name': d['name'], 'file': d['file'], 'color': COLORS[i % len(COLORS)]} for i, d in enumerate(doms)],
        'tables': tables, 'edges': edges,
    }


def main():
    sc = json.load(open(os.path.join(HERE, 'schema.json'), encoding='utf-8'))
    data = compact(sc)
    js = open(os.path.join(SRC, 'app.js'), encoding='utf-8').read()
    css = open(os.path.join(SRC, 'app.css'), encoding='utf-8').read()
    tpl = open(os.path.join(SRC, 'template.html'), encoding='utf-8').read()
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('<!--', '<\\!--')
    html = tpl.replace('/*__CSS__*/', css).replace('/*__JS__*/', js.replace('</script', '<\\/script')).replace('__DATA__', blob)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'index.html')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    size = os.path.getsize(path)
    print('explorer/index.html %.2f MB (data %.2f MB), %d tables, %d edges' % (size / 1e6, len(blob) / 1e6, len(data['tables']), len(data['edges'])))
    ext = re.findall(r'(?:src|href)\s*=\s*["\']https?://[^"\']+', html) + re.findall(r'url\(\s*["\']?https?://', html) + re.findall(r'@import', html)
    if ext:
        print('WARNING: external references found:', ext[:5])
        return 1
    if size > 2.5e6:
        print('WARNING: explorer larger than 2.5 MB target')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
