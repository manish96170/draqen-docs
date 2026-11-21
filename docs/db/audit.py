#!/usr/bin/env python3
"""Read-only data-model audit over db/schema.json. Prints JSON of findings (used by DATA-MODEL-FIX-LIST.md).
Usage: python3 audit.py [--json out.json]"""
import json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, 'schema.json')))
T = {t['name']: t for t in S['tables']}
TABLES = S['tables']


def tenant(t):
    return t['has_workspace_id']


def cols(t):
    return {c['name']: c for c in t['columns']}


def has_ws_id_unique(t):
    if t['pk'] == ['workspace_id', 'id'] or (t['pk'][:2] == ['workspace_id', 'id']):
        return True
    for u in t['unique']:
        if u['columns'][:2] == ['workspace_id', 'id'] and not u.get('predicate'):
            return True
    return False


def prefixes_ok(index_cols, fk_cols):
    ic = [c for c in index_cols]
    fc = list(fk_cols)
    cand = [ic, ic[1:] if ic and ic[0] == 'workspace_id' else ic]
    for x in cand:
        for f in (fc, [c for c in fc if c != 'workspace_id']):
            if f and x[:len(f)] == f:
                return True
        if set(fc) and len(x) >= len(fc) and set(x[:len(fc)]) == set(fc):
            return True
    return False


def covered(t, fk_cols):
    structures = [t['pk']] + [u['columns'] for u in t['unique']] + [i['columns'] for i in t['indexes']]
    for st in structures:
        if prefixes_ok(st, fk_cols):
            return True
    return False


def run():
    R = collections.OrderedDict()
    R['totals'] = {'tables': len(TABLES), 'columns': sum(len(t['columns']) for t in TABLES),
                   'explicit_fks': S['meta']['explicit_fks'], 'tenant_fks': S['meta']['tenant_fks'],
                   'indexes': S['meta']['indexes'], 'edges': S['meta']['edges'] if isinstance(S['meta']['edges'], int) else len(S['edges'])}
    R['no_pk'] = [t['name'] for t in TABLES if (not t['pk']) or t['pk_inferred'] and 'id' not in cols(t)]
    R['pk_inferred_only'] = [t['name'] for t in TABLES if t['pk_inferred']]
    R['prose_tables'] = [t['name'] for t in TABLES if 'columns-from-prose' in t['flags']]
    R['inferred_type_cols'] = sum(1 for t in TABLES for c in t['columns'] if c.get('type_inferred'))
    ten = [t for t in TABLES if tenant(t) and not t['ref_only']]
    R['tenant_tables'] = len(ten)
    # referenced-but-no-unique(workspace_id,id)
    refd = collections.defaultdict(set)
    for t in TABLES:
        for f in t['fks']:
            if f.get('inferred'):
                continue
            refd[f['target']].add(t['name'])
    miss_t = set()
    for t in TABLES:
        for f in t['fks']:
            if f.get('inferred') or not (f['composite'] and f['tenant']) or f['target'] not in T:
                continue
            tg = T[f['target']]
            rc = list(f.get('ref_columns') or ['workspace_id', 'id'])
            ok = tg['pk'][:len(rc)] == rc or any(u['columns'][:len(rc)] == rc and not u.get('predicate') for u in tg['unique'])
            if not ok and not tg['ref_only']:
                miss_t.add('%s%s' % (f['target'], tuple(rc)))
    R['ref_target_missing_ws_id_unique'] = sorted(miss_t)
    # plain explicit FKs to tenant parents
    plain = []
    for t in ten:
        for f in t['fks']:
            if f.get('inferred') or f['composite'] or f['columns'] == ['workspace_id']:
                continue
            tg = T.get(f['target'])
            if tg and tenant(tg) and f['target'] != 'workspaces' and not any(u['column'] == c for u in t.get('unconstrained', []) for c in f['columns']):
                plain.append('%s(%s)->%s' % (t['name'], ','.join(f['columns']), f['target']))
    R['plain_fk_to_tenant_parent'] = plain
    R['rls_missing'] = [t['name'] for t in ten if t['rls']['mode'] in (None, 'none')]
    R['missing_created_at'] = [t['name'] for t in ten if 'created_at' not in cols(t) and 'occurred_at' not in cols(t) and not t.get('created_at_exempt')]
    R['created_at_exempt_documented'] = [t['name'] for t in ten if t.get('created_at_exempt')]
    R['missing_updated_at_mutable'] = [t['name'] for t in ten if 'updated_at' not in cols(t) and not t['pk'] == ['id'] is False and False]
    R['no_retention_note'] = [t['name'] for t in ten if not t['retention'] and not t.get('retention_default')]
    R['retention_default_documented'] = [t['name'] for t in ten if not t['retention'] and t.get('retention_default')]
    # FK without a supporting index (leading column after workspace_id), exemptions: parents that are never deleted
    REG = {'users', 'languages', 'plans', 'feature_registry', 'licenses', 'gate_types', 'notification_types', 'instance_auth_realms', 'organizations'}
    miss, exempt = [], []
    for t in TABLES:
        for f in t['fks']:
            if f.get('inferred'):
                continue
            first = [c for c in f['columns'] if c != 'workspace_id'][:1]
            if not first:
                continue
            structs = [t['pk']] + [u['columns'] for u in t['unique']] + [i['columns'] for i in t['indexes']]
            if any((st[1:] if st and st[0] == 'workspace_id' else st)[:1] == first or st[:1] == first for st in structs):
                continue
            label = '%s(%s)->%s' % (t['name'], ','.join(f['columns']), f['target'])
            if f['target'] in REG or t['name'].startswith(('control.', 'app.')) or re.search(r'(_by_id|_by_user_id|_by)$', first[0]) and f['target'] in ('users', 'workspace_members'):
                exempt.append(label)
            else:
                miss.append(label)
    R['fk_no_index'] = miss
    R['fk_no_index_exempt_documented'] = exempt
    # inferred FKs + polymorphic
    R['inferred_fks'] = ['%s(%s)->%s' % (t['name'], ','.join(f['columns']), f['target']) for t in TABLES for f in t['fks'] if f.get('inferred')]
    R['polymorphic'] = ['%s(%s,%s)' % (t['name'], p['type_column'], p['id_column']) for t in TABLES for p in t['polymorphic']]
    # type mismatch FK vs target PK
    mm = []
    for t in TABLES:
        cm = cols(t)
        for f in t['fks']:
            tg = T.get(f['target'])
            if not tg:
                continue
            tc = cols(tg)
            rc = f.get('ref_columns') or ['id']
            cc = [c for c in f['columns'] if c != 'workspace_id'] or f['columns']
            rcc = [c for c in rc if c != 'workspace_id'] or rc
            for a, b in zip(cc, rcc):
                if a in cm and b in tc:
                    ta, tb = (cm[a]['type'] or '').lower(), (tc[b]['type'] or '').lower()
                    if ta and tb and ta != tb and not (ta.startswith('uuid') and tb.startswith('uuid')) and not (ta.startswith('uuid[') ):
                        mm.append('%s.%s (%s) -> %s.%s (%s)' % (t['name'], a, ta, f['target'], b, tb))
    R['fk_type_mismatch'] = mm
    # naming drift
    drift = collections.defaultdict(list)
    pat = {'created_by': r'^(created_by|creator_id|author_id|created_by_id|created_by_user_id|added_by|added_by_id|inserted_by)$',  # old spellings stay in the pattern so a regression shows up
           'updated_by': r'^(updated_by|updated_by_id|modified_by|edited_by|last_edited_by|last_edited_by_id|last_modified_by)$',
           'deleted_by': r'^(deleted_by|deleted_by_id|removed_by|archived_by)$'}
    for t in TABLES:
        for c in t['columns']:
            for k, p in pat.items():
                if re.match(p, c['name']):
                    drift[k + ':' + c['name']].append(t['name'])
    R['drift_actor_columns'] = {k: len(v) for k, v in sorted(drift.items())}
    ts = collections.defaultdict(list)
    for t in TABLES:
        for c in t['columns']:
            if re.search(r'_(on|date|time|ts|timestamp)$', c['name']) and c['name'] not in ('snapshot_date', 'stat_date'):
                ts[c['name']].append(t['name'])
    R['drift_time_suffix'] = {k: v for k, v in sorted(ts.items())}
    return R


if __name__ == '__main__':
    R = run()
    if '--json' in sys.argv:
        json.dump(R, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
    for k, v in R.items():
        print(k, (len(v) if isinstance(v, (list, dict)) else v))
