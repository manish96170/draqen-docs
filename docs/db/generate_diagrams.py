#!/usr/bin/env python3
"""Generate GitHub-renderable Mermaid diagrams and reference docs from db/schema.json.

Writes (all under db/): README.md (index part, regenerate section preserved), er/*.md, tables/*.md,
relationships.md. Python 3 stdlib only. Run after extract.py (see build.sh).
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_COLS = 36

DOMAIN_TITLES = {
    'identity-access': 'Identity and access',
    'issues-core': 'Issues core',
    'workflow-fields-config': 'Workflow, fields, config',
    'planning-views-content': 'Planning, views, content',
    'service-desk': 'Service desk',
    'automation-integrations-platform': 'Automation, integrations, platform',
}
DOMAIN_COLORS = {
    'identity-access': '#2563eb', 'issues-core': '#16a34a', 'workflow-fields-config': '#d97706',
    'planning-views-content': '#9333ea', 'service-desk': '#dc2626', 'automation-integrations-platform': '#0891b2',
}


def sec_parts(t):
    s = t['source'].get('section') or ''
    out = []
    for p in s.split('.'):
        m = re.match(r'(\d+)([a-z]?)', p)
        out.append((int(m.group(1)), m.group(2)) if m else (0, ''))
    return out


def minor(t):
    p = sec_parts(t)
    return p[1][0] if len(p) > 1 else 0


def major(t):
    s = t['source'].get('section') or ''
    mm = re.match(r'(\d+[a-z]?)', s)
    return mm.group(1) if mm else '?'


def subsystems(domain):
    if domain == 'identity-access':
        return [
            ('tenancy-users', 'Tenancy, users and authentication', lambda t: major(t) == '3' and minor(t) <= 7),
            ('membership-teams', 'Membership, invitations, organisations, teams', lambda t: major(t) == '3' and 8 <= minor(t) <= 14),
            ('roles-permissions', 'Permissions, roles, groups', lambda t: major(t) == '3' and 15 <= minor(t) <= 19),
            ('apps-access-tools', 'Apps, API keys, OAuth, access tools, shares, instance admin', lambda t: True),
        ]
    if domain == 'issues-core':
        return [
            ('issue-core', 'Issues, types, counters, assignees, labels, relations', lambda t: major(t) == '3' and minor(t) <= 14),
            ('comments-files', 'Comments, reactions, mentions, files, attachments', lambda t: major(t) == '3' and 15 <= minor(t) <= 19),
            ('worklogs-events-security', 'Checklists, worklogs, drafts, events, undo, security levels', lambda t: True),
        ]
    if domain == 'workflow-fields-config':
        return [
            ('workflow-engine', 'Workflow engine', lambda t: major(t) == '3' and minor(t) <= 8),
            ('custom-fields', 'Custom fields and field configuration', lambda t: major(t) == '3' and 9 <= minor(t) <= 18),
            ('blueprints-branding', 'Terminology, blueprints, branding, regional', lambda t: major(t) == '3' and 19 <= minor(t) <= 28),
            ('settings-config', 'Settings, drafts, versions, preferences', lambda t: True),
        ]
    if domain == 'planning-views-content':
        return [
            ('projects', 'Projects', lambda t: major(t) == '5'),
            ('cycles-releases', 'Cycles, releases, share links', lambda t: major(t) in ('6', '7', '8')),
            ('views-favorites', 'Saved views, favorites, recents', lambda t: major(t) in ('9', '10')),
            ('dashboards', 'Dashboards', lambda t: major(t) == '11'),
            ('analytics', 'Analytics rollups', lambda t: major(t) == '12'),
            ('documents', 'Documents and collaboration', lambda t: major(t) == '13'),
            ('knowledge-base', 'Knowledge base and planning history', lambda t: True),
        ]
    if domain == 'service-desk':
        return [
            ('customers', 'Customers, contacts, requests', lambda t: major(t) == '3'),
            ('sla', 'SLA policies, calendars, timers', lambda t: major(t) == '4'),
            ('templates-csat', 'Canned responses, macros, CSAT', lambda t: major(t) == '5'),
            ('email-intake', 'Email channel, intake, presence', lambda t: True),
        ]
    if domain == 'automation-integrations-platform':
        return [
            ('rules-webhooks', 'Rules engine and webhooks', lambda t: major(t) in ('3', '4')),
            ('integrations-git', 'Integrations and Git', lambda t: major(t) in ('5', '6')),
            ('routing-notifications', 'Channel routing and notifications', lambda t: major(t) in ('7', '8')),
            ('queue-outbox', 'Queue, outbox, sync id, idempotency', lambda t: major(t) == '9'),
            ('import-sync-export', 'Import, sync connectors, export', lambda t: major(t) in ('10', '11')),
            ('audit-retention-platform', 'Audit, retention, translation, AI, flags', lambda t: major(t) in ('12', '14', '15', '16', '17')),
            ('plans-billing', 'Plans, entitlements, usage, billing', lambda t: major(t) == '13'),
            ('licensing-code-reviews', 'Licences, abuse state, code reviews', lambda t: major(t) in ('28', '29')),
            ('control-plane', 'Multi-company control plane', lambda t: True),
        ]
    return [('all', 'All', lambda t: True)]


def mid(name):
    return name.replace('.', '__').replace('-', '_')


def mtype(ty):
    ty = (ty or 'text').strip()
    arr = '[]' in ty
    parts = re.sub(r'\(.*?\)', '', ty).replace('[]', '').strip().split()
    base = parts[0] if parts else 'text'
    base = re.sub(r'[^A-Za-z0-9_]', '_', base) or 'text'
    return base + ('_array' if arr else '')


def mcomment(s, n=60):
    s = re.sub(r'[`"\n\r]', '', s or '').strip()
    return s[:n].replace('{', '(').replace('}', ')')


def md_cell(s, n=220):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    if len(s) > n:
        s = s[:n - 1] + '…'
    return s.replace('|', '\\|').replace('<', '&lt;').replace('>', '&gt;')


def anchor_of(n):
    return re.sub(r'[^a-z0-9_\- ]', '', n.lower().replace('.', '')).replace(' ', '-')


def main():
    sc = json.load(open(os.path.join(HERE, 'schema.json'), encoding='utf-8'))
    T = OrderedDict((t['name'], t) for t in sc['tables'])
    E = sc['edges']
    doms = [d['key'] for d in sc['meta']['domains']]
    domnum = {d['key']: d['num'] for d in sc['meta']['domains']}
    domfile = {d['key']: d['file'] for d in sc['meta']['domains']}
    for sub in ('er', 'tables'):
        os.makedirs(os.path.join(HERE, sub), exist_ok=True)
        for f in os.listdir(os.path.join(HERE, sub)):
            if f.endswith('.md'):
                os.remove(os.path.join(HERE, sub, f))

    fk_edges = [e for e in E if e['kind'] in ('fk', 'tenant', 'composite')]
    in_deg = Counter(e['to'] for e in fk_edges)
    out_deg = Counter(e['from'] for e in fk_edges)
    refs_from = defaultdict(list)
    for e in fk_edges:
        refs_from[e['to']].append(e)

    groups = OrderedDict()
    for d in doms:
        subs = subsystems(d)
        for slug, title, pred in subs:
            groups[(d, slug)] = {'title': title, 'tables': [], 'domain': d, 'slug': slug}
        for t in T.values():
            if t['domain'] != d:
                continue
            for slug, title, pred in subs:
                if pred(t):
                    groups[(d, slug)]['tables'].append(t['name'])
                    break
    final = OrderedDict()
    for key, g in groups.items():
        names = g['tables']
        if not names:
            continue
        if len(names) <= 25:
            final[key] = g
        else:
            n = (len(names) + 19) // 20
            size = (len(names) + n - 1) // n
            for i in range(n):
                k2 = (key[0], '%s-part%d' % (key[1], i + 1))
                final[k2] = {'title': '%s (part %d of %d)' % (g['title'], i + 1, n), 'tables': names[i * size:(i + 1) * size], 'domain': key[0], 'slug': '%s-part%d' % (key[1], i + 1)}
    groups = final
    table_group = {}
    for key, g in groups.items():
        for n in g['tables']:
            table_group[n] = key

    def er_file(key):
        return 'er/%s-%s-%s.md' % (domnum[key[0]], key[0], key[1])

    def entity_block(t, pkfk_only=False, stub=False, cap=MAX_COLS):
        lines = ['  %s {' % mid(t['name'])]
        uk_cols = {u['columns'][0] for u in t['unique'] if len(u['columns']) == 1 and not u['predicate']}
        cols = t['columns']
        if stub:
            cols = [c for c in cols if c['is_pk']] or cols[:1]
        elif pkfk_only:
            cols = [c for c in cols if c['is_pk'] or (c['is_fk'] and not c.get('fk_inferred'))] or cols[:1]
        elif len(cols) > cap:
            shown = {id(c) for c in cols if c['is_pk'] or c['is_fk'] or c['name'] in uk_cols}
            for c in cols:
                if len(shown) >= cap:
                    break
                shown.add(id(c))
            cols = [c for c in cols if id(c) in shown]
        total = len(t['columns'])
        for c in cols:
            keys = []
            if c['is_pk']:
                keys.append('PK')
            if c['is_fk']:
                keys.append('FK')
            if c['name'] in uk_cols and not c['is_pk']:
                keys.append('UK')
            k = (' ' + ','.join(keys)) if keys else ''
            cm = ''
            if c['is_fk'] and c['ref_table']:
                cm = ' "%s"' % mcomment('-> %s' % c['ref_table'])
            elif c['nullable'] is True and not keys and not stub:
                cm = ' "null"'
            lines.append('    %s %s%s%s' % (mtype(c['type']), re.sub(r'[^A-Za-z0-9_]', '_', c['name']), k, cm))
        if len(cols) < total and not stub and not pkfk_only:
            lines.append('    text more_columns "+%d more, see tables doc"' % (total - len(cols)))
        lines.append('  }')
        return '\n'.join(lines)

    def rel_line(e):
        child, parent = e['from'], e['to']
        col = [c for c in e['columns'] if c != 'workspace_id']
        label = ', '.join(col) if col else 'fk'
        if e['kind'] == 'tenant':
            label += ' (tenant)'
        if e.get('source') == 'erd':
            label = (e.get('label') or 'fk') + ' (erd)'
        label = mcomment(label, 50) or 'fk'
        p = '|o' if e.get('nullable') else '||'
        c = 'o|' if e.get('one_to_one') else 'o{'
        link = '..' if (e.get('inferred') or e.get('source') == 'erd') else '--'
        return '  %s %s%s%s %s : "%s"' % (mid(parent), p, link, c, mid(child), label)

    def build_er(names, cap=MAX_COLS):
        nameset = set(names)
        rels, stubs, seen = [], OrderedDict(), set()
        for e in fk_edges:
            if e['from'] in nameset and e['to'] in T:
                if e['to'] not in nameset:
                    stubs[e['to']] = True
                key = (e['from'], e['to'], tuple(e['columns']), e.get('source'))
                if key in seen:
                    continue
                seen.add(key)
                rels.append(e)
        out = ['erDiagram']
        for n in names:
            out.append(entity_block(T[n], cap=cap))
        for s in stubs:
            out.append(entity_block(T[s], stub=True))
        for e in rels:
            out.append(rel_line(e))
        return '\n'.join(out), len(stubs), len(rels)

    legend = ('**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. '
              'Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. '
              'Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. '
              'Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. '
              'Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. '
              'Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).')
    er_index = []
    mermaid_blocks = 0
    for key, g in groups.items():
        d = key[0]
        cap = MAX_COLS
        dia, nstub, nrel = build_er(g['tables'], cap)
        while len(dia) > 42000 and cap > 8:
            cap -= 6
            dia, nstub, nrel = build_er(g['tables'], cap)
        md = ['# %s: %s\n' % (DOMAIN_TITLES[d], g['title'])]
        md.append('Domain `%s` (data-model file `%s`). %d tables, %d relationships drawn, %d stub entities for tables of other subsystems.\n' % (d, domfile[d], len(g['tables']), nrel, nstub))
        md.append(legend + '\n')
        md.append('```mermaid\n%s\n```\n' % dia)
        md.append('## Tables in this diagram\n')
        md.append('| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |')
        md.append('|---|---|---|---|---|---|')
        for n in g['tables']:
            t = T[n]
            md.append('| [`%s`](../tables/%s-%s.md#%s) | %d | %s | %d | %d | %s |' % (
                n, domnum[t['domain']], t['domain'], anchor_of(n),
                len(t['columns']), ', '.join('`%s`' % x for x in t['pk']) or '-', out_deg[n], in_deg[n], ', '.join(t['tags']) or '-'))
        md.append('')
        md.append('Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)\n')
        fn = er_file(key)
        with open(os.path.join(HERE, fn), 'w', encoding='utf-8') as f:
            f.write('\n'.join(md))
        er_index.append((key, fn, len(g['tables']), nrel, nstub, len(dia)))
        mermaid_blocks += 1

    dom_of = {n: t['domain'] for n, t in T.items()}
    cross = Counter()
    for e in fk_edges:
        if e.get('source') == 'table' and not e.get('inferred') and e['to'] in dom_of and e['from'] in dom_of:
            cross[(dom_of[e['from']], dom_of[e['to']])] += 1

    central = sorted(T, key=lambda n: -(in_deg[n] * 2 + out_deg[n]))[:30]
    fl = ['flowchart LR']
    for d in doms:
        n = sum(1 for t in T.values() if t['domain'] == d)
        fl.append('  %s["%s %s<br/>%d tables"]' % (d.replace('-', '_'), domnum[d], DOMAIN_TITLES[d].replace(',', ''), n))
    for (a, b), c in sorted(cross.items()):
        if a != b:
            fl.append('  %s -->|"%d"| %s' % (a.replace('-', '_'), c, b.replace('-', '_')))
    for d in doms:
        fl.append('  style %s fill:%s,color:#fff,stroke:#fff' % (d.replace('-', '_'), DOMAIN_COLORS[d]))
    ov = ['# Draqen database: overview\n']
    ov.append('Domain-level view and the most central tables. Numbers on the arrows are FK counts (child domain -> parent domain), counting only FKs written in the data-model files (inferred FKs excluded).\n')
    ov.append('## Domains\n')
    ov.append('```mermaid\n%s\n```\n' % '\n'.join(fl))
    cset = set(central)
    out = ['erDiagram']
    for n in central:
        out.append(entity_block(T[n], pkfk_only=True))
    seen = set()
    for e in fk_edges:
        if e['from'] in cset and e['to'] in cset and e.get('source') == 'table':
            k = (e['from'], e['to'], tuple(e['columns']))
            if k in seen:
                continue
            seen.add(k)
            out.append(rel_line(e))
    ov.append('## The 30 most central tables\n')
    ov.append('Ranked by incoming FKs (x2) plus outgoing FKs. Only PK and FK columns are shown. ' + legend + '\n')
    ov.append('```mermaid\n%s\n```\n' % '\n'.join(out))
    ov.append('| # | Table | Domain | Incoming FKs | Outgoing FKs |')
    ov.append('|---|---|---|---|---|')
    for i, n in enumerate(central, 1):
        ov.append('| %d | `%s` | %s | %d | %d |' % (i, n, T[n]['domain'], in_deg[n], out_deg[n]))
    ov.append('\nBack to [index](../README.md)\n')
    with open(os.path.join(HERE, 'er', '00-overview.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(ov))
    mermaid_blocks += 2

    def table_doc(t):
        n = t['name']
        o = ['### `%s`\n' % n]
        meta = ['domain `%s`' % t['domain'], 'scope **%s**' % t['scope']]
        if t['tags']:
            meta.append('tags: ' + ', '.join('`%s`' % x for x in t['tags']))
        if t['ref_only']:
            meta.append('reference-only copy (owner %s)' % (t.get('owner') or '?'))
        o.append(' · '.join(meta) + '  ')
        o.append('Source: [`%s`](../../data-model/%s#%s) (line %d%s)\n' % (t['source']['file'], t['source']['file'], t['source']['anchor'], t['source']['line'], (', section ' + t['source']['section']) if t['source'].get('section') else ''))
        if t['purpose']:
            o.append('**Purpose.** ' + md_cell(t['purpose'], 420) + '\n')
        o.append('| Column | Type | Null | Default | Keys | Notes |')
        o.append('|---|---|---|---|---|---|')
        uk = {u['columns'][0] for u in t['unique'] if len(u['columns']) == 1}
        for c in t['columns']:
            keys = []
            if c['is_pk']:
                keys.append('PK')
            if c['is_fk']:
                keys.append('FK -> `%s`%s' % (c['ref_table'], '.' + c['ref_column'] if c['ref_column'] else '') + ('?' if c.get('fk_inferred') else ''))
            if c['name'] in uk:
                keys.append('UK')
            nl = {True: 'yes', False: 'no', None: '?'}[c['nullable']]
            ty = c['type'] + ('~' if c.get('type_inferred') else '')
            o.append('| `%s` | %s | %s | %s | %s | %s |' % (c['name'], md_cell(ty, 40), nl, md_cell(c['default'], 40), md_cell(', '.join(keys), 70), md_cell(c['notes'], 200)))
        o.append('')
        if t['pk']:
            o.append('- **PK** (%s): %s' % ('inferred' if t.get('pk_inferred') else 'documented', ', '.join('`%s`' % x for x in t['pk'])))
        for u in t['unique']:
            o.append('- **Unique** (%s)%s' % (', '.join(md_cell(x, 40) for x in u['columns']), (' WHERE ' + md_cell(u['predicate'], 90)) if u['predicate'] else ''))
        for f in t['fks']:
            kind = {'tenant': 'tenant composite FK', 'composite': 'composite FK', 'fk': 'FK'}[f['kind']]
            o.append('- **%s%s**: (%s) -> `%s`(%s)%s' % (kind, ' (inferred)' if f.get('inferred') else '', ', '.join(f['columns']), f['target'], ', '.join(f['ref_columns'] or []), (' ON DELETE ' + f['on_delete']) if f.get('on_delete') else ''))
        for p in t['polymorphic']:
            o.append('- **Polymorphic ref**: (`%s`, `%s`)%s' % (p['type_column'], p['id_column'], (' -> ' + ', '.join('`%s`' % x for x in p['targets'])) if p['targets'] else ' (targets not stated)'))
        for c in t['checks'][:12]:
            o.append('- **CHECK** `%s`' % md_cell(c, 160).replace('`', "'"))
        if len(t['checks']) > 12:
            o.append('- ... %d more CHECK constraints in the source' % (len(t['checks']) - 12))
        if t['indexes']:
            o.append('')
            o.append('| Index | Columns | Predicate | Method | Purpose |')
            o.append('|---|---|---|---|---|')
            for i in t['indexes'][:60]:
                o.append('| %s | %s | %s | %s | %s |' % (md_cell(('UNIQUE ' if i['unique'] else '') + (i.get('name') or ''), 60), md_cell(', '.join(i['columns']), 90), md_cell(i.get('predicate') or '', 90), i.get('method') or '', md_cell(i.get('purpose') or '', 110)))
            if len(t['indexes']) > 60:
                o.append('| ... | %d more | | | |' % (len(t['indexes']) - 60))
        extra = []
        if t['rls'].get('mode'):
            extra.append('RLS: **%s**%s' % (t['rls']['mode'], (' - ' + md_cell(t['rls']['note'], 200)) if t['rls'].get('note') else ''))
        for ptxt in t['partitioning'][:2]:
            extra.append('Partitioning: ' + md_cell(ptxt, 240))
        for rt in t['retention'][:2]:
            extra.append(md_cell(rt, 240))
        if t['events']:
            extra.append('Events: ' + ', '.join('`%s`' % x for x in t['events'][:14]) + (' ...' if len(t['events']) > 14 else ''))
        if t['atoms']:
            extra.append('Permission atoms: ' + ', '.join('`%s`' % x for x in t['atoms'][:14]) + (' ...' if len(t['atoms']) > 14 else ''))
        if t['jsonb']:
            extra.append('JSONB columns: ' + ', '.join('`%s`%s' % (j['column'], (' (v%s)' % j['version']) if j.get('version') else '') for j in t['jsonb'][:14]))
        refs = refs_from.get(n, [])
        if refs:
            rr = sorted({e['from'] for e in refs})
            extra.append('Referenced by (%d): ' % len(rr) + ', '.join('`%s`' % x for x in rr[:18]) + (' ...' if len(rr) > 18 else ''))
        if n in table_group:
            gk = table_group[n]
            extra.append('Diagram: [%s](../%s)' % (groups[gk]['title'], er_file(gk)))
        if extra:
            o.append('')
            for x in extra:
                o.append('- ' + x)
        o.append('')
        return '\n'.join(o)

    table_files = []
    for d in doms:
        ts = [t for t in T.values() if t['domain'] == d]
        fn = 'tables/%s-%s.md' % (domnum[d], d)
        md = ['# %s: table reference (%d tables)\n' % (DOMAIN_TITLES[d], len(ts))]
        md.append('Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.\n')
        md.append('## Contents\n')
        md.append(', '.join('[`%s`](#%s)' % (t['name'], anchor_of(t['name'])) for t in ts) + '\n')
        for t in ts:
            md.append(table_doc(t))
        text = '\n'.join(md)
        with open(os.path.join(HERE, fn), 'w', encoding='utf-8') as f:
            f.write(text)
        table_files.append((d, fn, len(ts), len(text)))

    rel = ['# Relationships\n']
    rel.append('Generated from `schema.json`. Counts include only FKs written in the data-model files unless noted.\n')
    rel.append('## FK counts between domains (row = child domain, column = parent domain)\n')
    rel.append('| child / parent | ' + ' | '.join(domnum[d] for d in doms) + ' | total out |')
    rel.append('|---|' + '---|' * (len(doms) + 1))
    for a in doms:
        row = [str(cross.get((a, b), 0)) if cross.get((a, b), 0) else '.' for b in doms]
        rel.append('| %s %s | %s | %d |' % (domnum[a], a, ' | '.join(row), sum(cross.get((a, b), 0) for b in doms)))
    rel.append('')
    rel.append('Cross-domain FKs only (a != b): %d; same-domain FKs: %d.\n' % (sum(c for (a, b), c in cross.items() if a != b), sum(c for (a, b), c in cross.items() if a == b)))
    rel.append('## Top 20 most referenced tables\n')
    rel.append('| # | Table | Domain | Incoming FKs | Distinct child tables |')
    rel.append('|---|---|---|---|---|')
    for i, n in enumerate(sorted(T, key=lambda n: -in_deg[n])[:20], 1):
        rel.append('| %d | `%s` | %s | %d | %d |' % (i, n, T[n]['domain'], in_deg[n], len({e['from'] for e in refs_from[n]})))
    rel.append('')
    tenant = [e for e in E if e['kind'] == 'tenant']
    rel.append('## The tenant composite FK pattern\n')
    rel.append('Rows can never cross tenants because every FK between tenant tables is composite and carries `workspace_id` ([`00-conventions.md`](../data-model/00-conventions.md)):\n')
    rel.append("```sql\nFOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id)\n-- requires on the parent: UNIQUE (workspace_id, id)\n-- plus RLS: USING (workspace_id = current_setting('app.workspace_id')::uuid)\n```\n")
    rel.append('This extraction found **%d** composite tenant FKs out of %d FK edges in total; the rest are plain FKs to global or instance-level tables (`users`, `plans`, `languages`), inferred FKs, or logical references on partitioned log tables.\n' % (len(tenant), len(fk_edges)))
    byp = Counter(e['to'] for e in tenant)
    rel.append('Parents that receive the most tenant composite FKs:\n')
    rel.append('| Parent | Tenant FKs |')
    rel.append('|---|---|')
    for n, c in byp.most_common(12):
        rel.append('| `%s` | %d |' % (n, c))
    rel.append('')
    rel.append('## Polymorphic references (no FK, validated by trigger or service)\n')
    pcount = sum(len(t['polymorphic']) for t in T.values())
    rel.append('%d `<x>_type` / `<x>_id` column pairs have no FK. Examples with known targets:\n' % pcount)
    rel.append('| Table | Type column | Id column | Known targets |')
    rel.append('|---|---|---|---|')
    for n, p in [(t['name'], p) for t in T.values() for p in t['polymorphic'] if p['targets']][:25]:
        rel.append('| `%s` | `%s` | `%s` | %s |' % (n, p['type_column'], p['id_column'], ', '.join('`%s`' % x for x in p['targets'][:8])))
    rel.append('')
    rel.append('## All cross-domain FK edges, grouped\n')
    pairs = defaultdict(list)
    for e in fk_edges:
        if e.get('source') == 'table' and not e.get('inferred') and dom_of.get(e['from']) and dom_of.get(e['to']) and dom_of[e['from']] != dom_of[e['to']]:
            pairs[(dom_of[e['from']], dom_of[e['to']])].append(e)
    for (a, b), lst in sorted(pairs.items()):
        rel.append('<details><summary>%s -> %s (%d)</summary>\n' % (a, b, len(lst)))
        rel.append(', '.join('`%s.%s` -> `%s`' % (e['from'], ','.join(c for c in e['columns'] if c != 'workspace_id') or '?', e['to']) for e in lst[:80]) + (' ...' if len(lst) > 80 else ''))
        rel.append('\n</details>\n')
    rel.append('Back to [index](README.md)\n')
    with open(os.path.join(HERE, 'relationships.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(rel))

    meta = sc['meta']
    readme_path = os.path.join(HERE, 'README.md')
    regen = ("<!-- regen:start -->\n## Regenerate\n\n"
             "Every file in this folder except the scripts is generated. After any change to `docs/data-model/0[1-6]-*.md`:\n\n"
             "```bash\nbash docs/db/build.sh                 # extract -> diagrams -> explorer -> validations\n"
             "bash docs/db/build.sh --no-validate    # skip Mermaid and Playwright checks\n```\n\n"
             "| Step | Script | Output |\n|---|---|---|\n"
             "| 1 | `extract.py` (Python 3 stdlib) | `schema.json`, `EXTRACT-REPORT.md` |\n"
             "| 2 | `generate_diagrams.py` | `README.md` (this index), `er/*.md`, `tables/*.md`, `relationships.md` |\n"
             "| 3 | `build_explorer.py` (inlines `explorer-src/`) | `explorer/index.html` (one offline file) |\n"
             "| 4 | `validate_mermaid.py`, `test_explorer.js` | Mermaid syntax check of every block (mermaid-cli via `npx`), Playwright test and screenshots in `screens/` |\n\n"
             "Needs Python 3 and, for validation only, Node with `npx` (mermaid-cli, Playwright) and a Chrome/Chromium. The extractor never edits `docs/data-model/`. "
             "Read `EXTRACT-REPORT.md` after a run: it lists tables without columns, dangling FKs, duplicates and everything that was inferred rather than stated.\n<!-- regen:end -->")
    r = ['# Draqen database: diagrams and explorer\n']
    r.append('Everything here is **generated** from the six domain files in [`../data-model/`](../data-model/) (`01`..`06`); those files stay the source of truth. Snapshot: **%d tables, %d columns, %d FK edges (%d tenant composite), %d indexes** (generated %s).\n' % (meta['tables'], meta['columns'], len(fk_edges), meta['tenant_fks'], meta['indexes'], meta['generated']))
    r.append('## Start here\n')
    r.append('- **Interactive explorer (offline, one file):** `open docs/db/explorer/index.html` ([`explorer/index.html`](explorer/index.html)). Search, relationship graph, path finder, isolation and lifecycle views, deep links such as `index.html#table=issues`.')
    r.append('- **Diagrams on GitHub:** [overview](er/00-overview.md) then the per-subsystem files below.')
    r.append('- **Reference tables:** one file per domain in [`tables/`](tables/), every table with columns, constraints, indexes, events and atoms.')
    r.append('- [Relationships](relationships.md): cross-domain FK matrix, most referenced tables, tenant FK pattern.')
    r.append('- [EXTRACT-REPORT](EXTRACT-REPORT.md): counts, validation, what could not be parsed.\n')
    r.append('## Domains\n')
    r.append('```mermaid\n%s\n```\n' % '\n'.join(fl))
    r.append('| Domain | Tables | Columns | Diagrams | Reference |')
    r.append('|---|---|---|---|---|')
    for d in doms:
        ts = [t for t in T.values() if t['domain'] == d]
        dg = '<br/>'.join('[%s](%s)' % (groups[k]['title'], er_file(k)) for k in groups if k[0] == d)
        r.append('| %s %s | %d | %d | %s | [tables](tables/%s-%s.md) |' % (domnum[d], DOMAIN_TITLES[d], len(ts), sum(len(t['columns']) for t in ts), dg, domnum[d], d))
    r.append('')
    r.append('## How to read the diagrams\n')
    r.append(legend + '\n')
    r.append("Diagram files are split by subsystem so that each stays under ~25 tables and inside GitHub's Mermaid size limit. If a table has more than %d columns the diagram shows PK/FK/unique columns first and a `more_columns` line; the full list is in the reference file.\n" % MAX_COLS)
    r.append('## Multi-tenant key patterns\n')
    r.append('1. **Tenant key.** Every business table has `workspace_id uuid not null`; the roots are `workspaces` (tenant), global tables (`users`, `auth_identities`, `local_credentials`) and instance-level registries (`plans`, `languages`, `permission_atoms`, `setting_defs`, ...).')
    r.append('2. **Composite tenant FKs.** `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; each parent has `UNIQUE (workspace_id, id)`. Users are referenced through `workspace_members (workspace_id, user_id)`.')
    r.append("3. **RLS.** `USING (workspace_id = current_setting('app.workspace_id')::uuid)` with `FORCE ROW LEVEL SECURITY`; the GUC is set per transaction by `app.set_context(...)` and read without `missing_ok` (fail closed). System-only tables (`SYS-ONLY`) have no tenant policy; instance-level registries are read-only to tenants.")
    r.append('4. **Logical references.** Partitioned append-only logs (`audit_log`, `rule_runs`, `webhook_deliveries`, `notifications`, ...) use logical references (no FK) to non-partitioned parents so partitions can be dropped independently.')
    r.append('5. **Polymorphic references.** `<x>_type` + `<x>_id` pairs (scope targets, subjects, actors) are validated by trigger or service, not by FK.\n')
    r.append('## Conventions summary (from [`00-conventions.md`](../data-model/00-conventions.md))\n')
    r.append('- snake_case plural tables, `<singular>_id` FKs, `*_at timestamptz`, booleans `is_/has_`; PK `id uuid` (UUIDv7, app-side); composite PK only for pure join tables.')
    r.append('- Enums are `text` + `CHECK`; JSONB only for custom-field values, documented config blobs and snapshots (each documents its schema and `v` key); rich text is `*_json` + `*_text`.')
    r.append('- Standard columns `created_at`, `updated_at`, `version` on editable aggregates, `archived_at`/`deleted_at` for soft delete, `sort_key text collate "C"` for ordering.')
    r.append('- Append-only high-volume tables are range-partitioned by month on `created_at` (daily for `outbox`, `consumer_inbox`); every FK has an index; keyset paging, no OFFSET.')
    r.append('- Search: `tsvector` generated columns + GIN, trigram for key/title, embeddings only in `embeddings` (pgvector).\n')
    r.append('## Diagram files\n')
    r.append('| File | Tables | Relationships | Stubs | Mermaid size (chars) |')
    r.append('|---|---|---|---|---|')
    r.append('| [er/00-overview.md](er/00-overview.md) | 30 central | - | - | - |')
    for key, fn, nt, nrel, nstub, size in er_index:
        r.append('| [%s](%s) | %d | %d | %d | %d |' % (fn, fn, nt, nrel, nstub, size))
    r.append('')
    r.append(regen + '\n')
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(r))

    summary = {'diagram_files': len(er_index) + 1, 'mermaid_blocks': mermaid_blocks, 'groups': len(groups)}
    print('diagram files=%d mermaid blocks=%d groups=%d' % (len(er_index) + 1, mermaid_blocks + 1, len(groups)))
    for d, fn, n, size in table_files:
        print('  %s %d tables %d KB' % (fn, n, size // 1024))
    print('  max mermaid size', max(x[5] for x in er_index))
    return 0


if __name__ == '__main__':
    sys.exit(main())
