#!/usr/bin/env python3
"""Apply every generated DDL statement to an empty PostgreSQL 16 (docker) and list failures.

Usage: python3 docs/db/ddl-check/check.py [--keep]
  1. CREATE TABLE per table from schema.json (columns in order, blank type -> text, PK and plain unique keys, no FKs,
     columns with source 'patch' skipped; those arrive through the ALTER TABLE ADD COLUMN statements).
  2. Every statement of docs/db/ddl/*.sql (one per line, trailing `-- comment` stripped), each reported on its own.
Exit code 1 on any error. Needs docker and the postgres:16-alpine image (pulled on demand).
"""
import glob, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.dirname(HERE)
TYPEMAP = {'double': 'double precision', 'ACTOR': 'text', 'bool': 'boolean', 'integer': 'int', 'halfvec(1024)': 'text', '': 'text'}


def q(n):
    return '"%s"' % n if not re.match(r'^[a-z_][a-z0-9_]*$', n) else n


def create_tables(schema):
    out = ['CREATE EXTENSION IF NOT EXISTS citext;']
    schemas = set()
    for t in schema['tables']:
        name = t['name']
        if '.' in name:
            schemas.add(name.split('.')[0])
    for s in sorted(schemas):
        out.append('CREATE SCHEMA IF NOT EXISTS %s;' % s)
    for t in schema['tables']:
        cols = [c for c in t['columns'] if c.get('source') != 'patch']
        seen, lines = set(), []
        for c in cols:
            if c['name'] in seen:
                continue
            seen.add(c['name'])
            typ = TYPEMAP.get(c['type'], c['type'])
            lines.append('  %s %s' % (q(c['name']), typ))
        pk = [c for c in (t.get('pk') or []) if c in seen]
        if pk:
            lines.append('  PRIMARY KEY (%s)' % ', '.join(q(c) for c in pk))
        for u in t.get('unique') or []:
            if u.get('predicate') or not all(c in seen for c in u['columns']):
                continue
            lines.append('  UNIQUE (%s)' % ', '.join(q(c) for c in u['columns']))
        out.append('CREATE TABLE %s (\n%s\n);' % (t['name'], ',\n'.join(lines)))
    return out


def statements():
    res = []
    for f in sorted(glob.glob(os.path.join(DB, 'ddl', '*.sql'))):
        for i, raw in enumerate(open(f, encoding='utf-8').read().split('\n'), 1):
            line = raw.strip()
            if not line or line.startswith('--'):
                continue
            stmt = line.split(' -- ')[0].strip()
            res.append((os.path.relpath(f, DB), i, stmt))
    return res


def main():
    schema = json.load(open(os.path.join(DB, 'schema.json')))
    stm = statements()
    name = 'draqen-ddl-check'
    subprocess.run(['docker', 'rm', '-fv', name], capture_output=True)
    subprocess.run(['docker', 'run', '-d', '--name', name, '-e', 'POSTGRES_PASSWORD=x', 'postgres:16-alpine'], check=True, capture_output=True)
    try:
        for _ in range(60):
            r = subprocess.run(['docker', 'exec', name, 'pg_isready', '-U', 'postgres'], capture_output=True)
            if r.returncode == 0:
                time.sleep(1)
                break
            time.sleep(1)
        base = '\n'.join(create_tables(schema))
        r = subprocess.run(['docker', 'exec', '-i', name, 'psql', '-U', 'postgres', '-v', 'ON_ERROR_STOP=0', '-q'], input=base, capture_output=True, text=True)
        base_err = [l for l in r.stderr.split('\n') if 'ERROR' in l]
        script = []
        for k, (f, ln, s) in enumerate(stm):
            script.append('\\warn @@%d' % k)
            script.append(s if s.endswith(';') else s + ';')
        cur, fails = None, []
        r = subprocess.run(['docker', 'exec', '-i', name, 'psql', '-U', 'postgres', '-q'], input='\n'.join(script), capture_output=True, text=True)
        for l in r.stderr.split('\n'):
            m = re.match(r'@@(\d+)', l)
            if m:
                cur = int(m.group(1))
            elif 'ERROR' in l and cur is not None:
                f, ln, s = stm[cur]
                fails.append((f, ln, l.strip(), s[:140]))
        print('tables created: %d, base errors: %d, statements: %d, failures: %d' % (len(schema['tables']), len(base_err), len(stm), len(fails)))
        for e in base_err[:20]:
            print('  BASE', e)
        for f in fails:
            print('  FAIL %s:%d %s | %s' % f)
        return 1 if fails or base_err else 0
    finally:
        if '--keep' not in sys.argv:
            subprocess.run(['docker', 'rm', '-fv', name], capture_output=True)


if __name__ == '__main__':
    sys.exit(main())
