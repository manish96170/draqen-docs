#!/usr/bin/env python3
"""Extract the Draqen database schema from docs/data-model/01..06 into db/schema.json.

Python 3 standard library only. Re-runnable: `python3 db/extract.py`.
Source of truth: ../data-model/0[1-6]-*.md (never edited). Writes:
  db/schema.json          machine readable schema (tables, columns, edges, claims)
  db/EXTRACT-REPORT.md    counts, validation results, parse ambiguities

Parsing is heuristic because the domain files are prose-heavy. Every guess is
flagged in the output (column.type_inferred, fk.inferred, table.flags, report).
"""
import json
import os
import re
import sys
import datetime
from collections import OrderedDict, defaultdict, Counter

# INST tables of 06 section 28/30 that never carry workspace_id (a Std macro or heading text must not add it)
INSTANCE_NO_WORKSPACE_ID = {'deployment_licences', 'trial_abuse_signals', 'instance_operator_scopes'}
HERE = os.path.dirname(os.path.abspath(__file__))
DM = os.path.normpath(os.path.join(HERE, '..', 'data-model'))

DOMAINS = [
    ('01', 'identity-access', '01-identity-access.md', 'Identity and access'),
    ('02', 'issues-core', '02-issues-core.md', 'Issues core'),
    ('03', 'workflow-fields-config', '03-workflow-fields-config.md', 'Workflow, fields, config'),
    ('04', 'planning-views-content', '04-planning-views-content.md', 'Planning, views, content'),
    ('05', 'service-desk', '05-service-desk.md', 'Service desk'),
    ('06', 'automation-integrations-platform', '06-automation-integrations-platform.md', 'Automation, integrations, platform'),
]
# 06 is split into sibling files (round 3, DEC-4); they keep the domain key 06 so explorer domain counts do not move
FILES = DOMAINS + [
    ('06', 'automation-integrations-platform', '06b-account-lifecycle.md', 'Automation, integrations, platform'),
    ('06', 'automation-integrations-platform', '06c-code-reviews.md', 'Automation, integrations, platform'),
    ('06', 'automation-integrations-platform', '06d-multi-company-control-plane.md', 'Automation, integrations, platform'),
    ('06', 'automation-integrations-platform', '06e-archive-tiering-and-browser-keys.md', 'Automation, integrations, platform'),
]
DOMAIN_BY_NUM = {d[0]: d for d in DOMAINS}
SCHEMAS = {'control', 'reporting', 'auth', 'authn', 'identity', 'app', 'instance'}
TYPES = {
    'uuid', 'text', 'int', 'integer', 'bigint', 'smallint', 'boolean', 'bool', 'timestamptz', 'timestamp',
    'date', 'jsonb', 'json', 'citext', 'bytea', 'numeric', 'decimal', 'real', 'float', 'double', 'interval',
    'inet', 'cidr', 'tsvector', 'vector', 'varchar', 'char', 'serial', 'bigserial', 'time', 'tstzrange',
    'daterange', 'int4', 'int8', 'float8', 'float4', 'smallserial', 'halfvec', 'ltree', 'point', 'tsquery', 'macaddr',
}
KW_NOT_COL = {'unique', 'check', 'index', 'primary', 'foreign', 'create', 'alter', 'pk', 'fk', 'constraint',
              'exclude', 'partition', 'using', 'where', 'select', 'insert', 'update', 'delete', 'on', 'set'}
STD_BY_DOMAIN = {
    '01': ['created_at', 'updated_at'], '02': ['created_at', 'updated_at'], '03': ['created_at', 'updated_at'],
    '05': ['id', 'workspace_id', 'created_at', 'updated_at'],
    '04': ['id', 'workspace_id', 'created_at', 'updated_at'], '06': ['id', 'workspace_id', 'created_at', 'updated_at'],
}
MACROS = {
    'ver': [('version', 'int', False, '1')],
    'soft': [('archived_at', 'timestamptz', True, None), ('deleted_at', 'timestamptz', True, None)],
    'actor': [('created_by_type', 'text', False, "'user'"), ('created_by_id', 'uuid', True, None)],
    'origin': [('origin', 'text', False, "'native'"), ('origin_source', 'text', True, None), ('import_job_id', 'uuid', True, None)],
}
STD_COLS = {
    'id': ('uuid', False, None), 'workspace_id': ('uuid', False, None),
    'created_at': ('timestamptz', False, 'now()'), 'updated_at': ('timestamptz', False, 'now()'),
}

RE_HEAD = re.compile(r'^(#{1,6})\s+(.*?)\s*$')
RE_SPAN = re.compile(r'`([^`]+)`')
RE_IDENT = re.compile(r'^[a-z][a-z0-9_]*$')
RE_MARKER = re.compile(
    r'^\s*(?:[-*]\s+)?(?:\*\*)?`([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)?)`(?:\*\*)?'
    r'((?:\s*\[[^\]]*\]|\s*\([^)]*\))*)\s*(?::|\.|$)')
RE_ENUMVAL = re.compile(r"'([^']+)'|`([a-z0-9_:\-\.]+)`")


RE_MARK_START = re.compile(r'^\s*(?:[-*]\s+)?\**`([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)?)`\**')


def find_markers(raw, cands):
    """Return list of (name, pos) where table definition markers start in this line."""
    found = []
    m = RE_MARK_START.match(raw)
    if m:
        rest = raw[m.end():]
        j = 0
        while True:
            r2 = rest[j:].lstrip()
            j = len(rest) - len(r2)
            if r2.startswith('['):
                k = r2.find(']')
                if k < 0:
                    break
                j += k + 1
            elif r2.startswith('('):
                inner, e = balanced(r2, 0)
                if inner is None:
                    break
                j += e
            else:
                break
        tail = rest[j:].strip()
        if tail == '' or tail.startswith(':'):
            found.append((m.group(1), 0))
    for nm in cands:
        mm = re.search(r'`' + re.escape(nm) + r'`(?:\s*\[[^\]]*\])*\s*(?:\((?:[^()]|\([^()]*\))*\))?\s*:', raw)
        if mm and not any(f[0] == nm for f in found):
            found.append((nm, mm.start()))
    found.sort(key=lambda x: x[1])
    return found


def gh_anchor(text, seen):
    t = text.replace('`', '').lower()
    t = re.sub(r'[^\w\- ]', '', t, flags=re.UNICODE)
    t = t.strip().replace(' ', '-')
    n = seen.get(t, 0)
    seen[t] = n + 1
    return t if n == 0 else '%s-%d' % (t, n)


def split_cells(line):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|') and not s.endswith('\\|'):
        s = s[:-1]
    cells = re.split(r'(?<!\\)\|', s)
    return [c.replace('\\|', '|').strip() for c in cells]


def is_sep(line):
    return bool(re.match(r'^\s*\|?\s*:?-{2,}', line)) and '|' in line


def is_row(line):
    return line.lstrip().startswith('|')


def clean_ticks(s):
    return s.replace('`', '').replace('*', '').strip()


def balanced(s, i):
    """s[i] == '(' -> (content, end_index_after_close) or (None, i)."""
    if i >= len(s) or s[i] != '(':
        return None, i
    d = 0
    for j in range(i, len(s)):
        if s[j] == '(':
            d += 1
        elif s[j] == ')':
            d -= 1
            if d == 0:
                return s[i + 1:j], j + 1
    return None, i


def split_top(s, sep=','):
    out, d, cur = [], 0, ''
    for ch in s:
        if ch in '([':
            d += 1
        elif ch in ')]':
            d -= 1
        if ch == sep and d == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out if x.strip()]


def cols_list(s):
    parts = split_top(s)
    return [re.sub(r'[`\s]', '', p) for p in parts]


def first_sentence(s, limit=420):
    s = re.sub(r'\s+', ' ', s).strip()
    m = re.search(r'(?<=[a-z0-9\)`])\.\s+[A-Z`\[]', s)
    out = s[:m.start() + 1] if m else s
    return out[:limit]


def plural_candidates(stem):
    c = [stem + 's', stem + 'es']
    if stem.endswith('y'):
        c.append(stem[:-1] + 'ies')
    c.append(stem)
    return c


# ----------------------------------------------------------------------------------------------
# Phase 1: sectioning
# ----------------------------------------------------------------------------------------------
class Section:
    def __init__(self, level, text, line, anchor, file_idx):
        self.level, self.heading, self.line, self.anchor = level, text, line, anchor
        self.body = []        # (lineno, text)
        self.file_idx = file_idx
        self.cands = []
        self.blocks = OrderedDict()
        self.pre = []         # text before any marker when several candidates
        self.parent = None
        self.fences = []      # (lang, lineno, content)


def heading_candidates(text):
    out = []
    text = re.sub(r'\([^)]*\)', ' ', text)
    for s in RE_SPAN.findall(text):
        s = s.strip()
        if RE_IDENT.match(s):
            out.append(s)
        elif re.match(r'^[a-z]+\.[a-z][a-z0-9_]*$', s) and s.split('.')[0] in SCHEMAS and s.split('.')[0] in ('control', 'reporting'):
            out.append(s)
    seen, res = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            res.append(c)
    return res


def read_sections(path, file_idx):
    with open(path, encoding='utf-8') as f:
        lines = f.read().split('\n')
    sections, cur, fence, fence_lang, seen = [], None, False, '', {}
    fence_start, fence_buf = 0, []
    mermaid = []
    for n, raw in enumerate(lines, 1):
        st = raw.strip()
        if st.startswith('```'):
            if not fence:
                fence, fence_lang, fence_start, fence_buf = True, st[3:].strip().lower(), n, []
            else:
                fence = False
                if fence_lang == 'mermaid':
                    mermaid.append((fence_start, '\n'.join(fence_buf)))
                if cur is not None:
                    cur.fences.append((fence_lang, fence_start, '\n'.join(fence_buf)))
            if cur is not None:
                cur.body.append((n, raw))
            continue
        if fence:
            fence_buf.append(raw)
            if cur is not None:
                cur.body.append((n, raw))
            continue
        m = RE_HEAD.match(raw)
        if m and len(m.group(1)) >= 2:
            cur = Section(len(m.group(1)), m.group(2), n, gh_anchor(m.group(2), seen), file_idx)
            cur.cands = heading_candidates(m.group(2))
            sections.append(cur)
            continue
        if m and len(m.group(1)) == 1:
            continue
        if cur is not None:
            cur.body.append((n, raw))
    return sections, mermaid, lines


# ----------------------------------------------------------------------------------------------
# Column parsing helpers
# ----------------------------------------------------------------------------------------------
def parse_type_cell(t):
    """Return (type, is_pk, nullable_hint, rest) from a type cell."""
    raw = clean_ticks(t)
    pk = bool(re.search(r'\bPK\b|PRIMARY KEY', raw, re.I))
    raw2 = re.sub(r'\b(PK|PRIMARY KEY)\b', '', raw, flags=re.I).strip()
    nullable = None
    if re.search(r'\bnot null\b', raw2, re.I):
        nullable = False
    elif re.search(r'\bnull\b', raw2, re.I):
        nullable = True
    m = re.match(r'([A-Za-z_][A-Za-z0-9_]*(?:\s*\([^)]*\))?(?:\[\])?)', raw2)
    ty = m.group(1).strip() if m else raw2[:30]
    return ty, pk, nullable, raw2


def split_parallel(cell, n):
    if n <= 1:
        return [cell]
    parts = [p.strip() for p in re.split(r'\s*/\s*', cell)]
    if len(parts) == n:
        return parts
    return [cell] * n


def split_names(cell):
    c = clean_ticks(cell)
    if re.match(r'^[a-z][a-z0-9_]*$', c):
        return [c]
    names = [x.strip() for x in re.split(r'\s*(?:/|,|\band\b|\+)\s*', c) if x.strip()]
    names = [re.sub(r'\(.*?\)', '', n).strip() for n in names]
    return [n for n in names if re.match(r'^[a-z][a-z0-9_]*$', n)] or [c]


def mk_col(name, ty, nullable, default, notes, pk=False, source='table'):
    return {
        'name': name, 'type': ty, 'nullable': nullable, 'default': default, 'notes': notes,
        'is_pk': pk, 'is_fk': False, 'ref_table': None, 'ref_column': None, 'source': source,
    }


def parse_columns_table(header, rows):
    """header: list of lower cells; rows: list of list of cells. -> (cols, macro_tokens)"""
    def idx(*names):
        for n in names:
            for i, h in enumerate(header):
                if h == n or h.startswith(n):
                    return i
        return None
    i_name = 0
    i_type = idx('type')
    i_null = idx('null')
    i_def = idx('default')
    i_notes = idx('notes', 'note', 'meaning', 'description', 'purpose', 'comment')
    cols, macros = [], set()
    for cells in rows:
        if not cells or not any(cells):
            continue
        namecell = cells[i_name]
        low = namecell.lower().replace('`', '').strip()
        if re.match(r'^(std|\[std\])(\s*\+.*)?$', low) or re.match(r'^\[?std\]?', low) and ('ver' in low or 'soft' in low or len(low) < 30):
            macros.add('std')
            for k in ('ver', 'soft', 'actor', 'origin'):
                if re.search(r'\b' + k + r'\b', low):
                    macros.add(k)
            if re.search(r'\bstd\b', low):
                continue
        if namecell.startswith('[') and ']' in namecell:
            for k in re.findall(r'\[(\w+)\]', namecell):
                macros.add(k)
            continue
        names = split_names(namecell)
        n = len(names)
        ty_cell = cells[i_type] if i_type is not None and i_type < len(cells) else ''
        nl_cell = cells[i_null] if i_null is not None and i_null < len(cells) else ''
        df_cell = cells[i_def] if i_def is not None and i_def < len(cells) else ''
        nt_cell = cells[i_notes] if i_notes is not None and i_notes < len(cells) else ''
        if i_notes is None and len(cells) > 1:
            used = {i_name, i_type, i_null, i_def}
            nt_cell = ' '.join(c for i, c in enumerate(cells) if i not in used and c)
        types = split_parallel(ty_cell, n)
        nulls = split_parallel(nl_cell, n)
        for k, nm in enumerate(names):
            if not RE_IDENT.match(nm):
                continue
            ty, pk, nhint, _ = parse_type_cell(types[k] if k < len(types) else '')
            nl = nulls[k].lower() if k < len(nulls) else ''
            nullable = None
            if nl.startswith('no') or nl.startswith('not'):
                nullable = False
            elif nl.startswith('yes') or nl == 'null':
                nullable = True
            elif nhint is not None:
                nullable = nhint
            default = clean_ticks(df_cell) or None
            if default in ('-', '—', ''):
                default = None
            notes = nt_cell.strip()
            if re.search(r'\bPK\b', notes) and not re.search(r'\bFK\b.*\bPK\b', notes) and not re.search(r'(?i)\bnot\W+(?:the |a )?PK\b', notes):
                pk = True
            cols.append(mk_col(nm, ty, nullable, default, notes, pk))
    return cols, macros


def infer_type(name):
    if name.endswith('_id') or name == 'id':
        return 'uuid'
    if name.endswith('_at'):
        return 'timestamptz'
    if name.startswith(('is_', 'has_', 'can_')):
        return 'boolean'
    if name.endswith('_date'):
        return 'date'
    if name.endswith(('_count', '_seconds', '_ms', '_s', '_days')):
        return 'int'
    if name.endswith('_json') or name.endswith('_snapshot'):
        return 'jsonb'
    return 'text'


def parse_typed_span(span):
    """`name type [not null] [default X] [check ...]` -> col dict or None"""
    s = span.strip()
    m = re.match(r'^([a-z][a-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?(?:\[\])?)(.*)$', s)
    if not m:
        return None
    name, ty, rest = m.group(1), m.group(2), m.group(3)
    base = re.sub(r'\(.*\)|\[\]', '', ty).lower()
    if name in KW_NOT_COL or base not in TYPES:
        return None
    nullable = None
    if re.search(r'\bnot null\b', rest, re.I):
        nullable = False
    elif re.search(r'\bnull\b', rest, re.I):
        nullable = True
    dm = re.search(r'\bdefault\s+(.+?)(?:\s+(?:check|not null|null|generated|references|unique|PK|FK)\b|$)', rest, re.I)
    default = dm.group(1).strip() if dm else None
    pk = bool(re.search(r'\bPK\b|primary key', rest, re.I))
    c = mk_col(name, ty, nullable, default, rest.strip(), pk, 'prose')
    ck = re.search(r'\bcheck\b\s*(?:in\s*)?(\(.*)$', rest, re.I)
    if ck:
        c['check'] = ck.group(0)[:200]
    return c


def parse_prose_columns(text):
    """Heuristic column extraction from prose. Returns (cols, ambiguous_flag)."""
    cols, seen = [], set()
    # runs of consecutive backtick spans joined by , ; / and
    pos = 0
    spans = [(m.start(), m.end(), m.group(1)) for m in RE_SPAN.finditer(text)]
    runs, cur = [], []
    for k, (a, b, s) in enumerate(spans):
        if cur:
            gap = text[cur[-1][1]:a]
            if re.fullmatch(r'\s*(?:\([^()`]{0,40}\))?\s*(?:,|;|/|\band\b|,\s*and|\bor\b)?\s*(?:\([^()`]{0,40}\))?\s*', gap):
                cur.append((a, b, s))
                continue
            runs.append(cur)
        cur = [(a, b, s)]
    if cur:
        runs.append(cur)
    colkw = [m.end() for m in re.finditer(r'(?i)\bcolumns?\b\s*(?:\([^)]*\))?\s*:', text)]
    for run in runs:
        typed = [parse_typed_span(s) for (_, _, s) in run]
        after_kw = any(0 <= run[0][0] - e <= 4 for e in colkw) or any(0 <= run[0][0] - e <= 40 and '`' not in text[e:run[0][0]] for e in colkw)
        std_prefix = re.search(r'(?:\[(?:std|actor|soft|ver|origin)\]\s*)+(?:columns)?\s*:\s*$', text[max(0, run[0][0] - 60):run[0][0]], re.I)
        has_typed = any(t is not None for t in typed)
        for (a, b, s), t in zip(run, typed):
            nxt_sp = next((x[0] for x in spans if x[0] >= b), len(text))
            tail = text[b:min(b + 80, nxt_sp)]
            if t is not None:
                if t['name'] not in seen:
                    seen.add(t['name'])
                    t['_tail'] = tail
                    cols.append(t)
            elif (has_typed or after_kw or std_prefix) and RE_IDENT.match(s) and s not in KW_NOT_COL and s not in seen:
                if s in ('true', 'false', 'null', 'none', 'user', 'app', 'system', 'rule', 'v'):
                    continue
                seen.add(s)
                c = mk_col(s, infer_type(s), None, None, '', False, 'prose')
                c['type_inferred'] = True
                c['_tail'] = tail
                cols.append(c)
            elif (has_typed or after_kw) and re.match(r'^[a-z][a-z0-9_]*(\s*/\s*[a-z][a-z0-9_]*)+$', s):
                for nm in re.split(r'\s*/\s*', s):
                    if nm not in seen and RE_IDENT.match(nm):
                        seen.add(nm)
                        c = mk_col(nm, infer_type(nm), None, None, '', False, 'prose')
                        c['type_inferred'] = True
                        cols.append(c)
    for (a, b, sp) in spans:
        if sp.startswith('(') and sp.endswith(')'):
            parts = split_top(sp[1:-1])
            typed_p = [parse_typed_span(x) for x in parts]
            if len(parts) >= 2 and sum(1 for x in typed_p if x) >= 2 and all(re.match(r'^[a-z][a-z0-9_]*(\s|$)', x) for x in parts):
                for x, tp in zip(parts, typed_p):
                    c = tp or parse_part_as_col(x)
                    if c and c['name'] not in seen:
                        seen.add(c['name'])
                        cols.append(c)
    return cols


COLISH = re.compile(r'(_id|_at|_date|_by|_count|_key|_ids)$')
NON_TABLES = {'seat_policy', 'reassign_user', 'draqen_auth', 'draqen_public', 'default_support_policy', 'support', 'blank',
              'created_at', 'set_context', 'v', 'config', 'text_conditions'}


def parse_part_as_col(part, source='prose'):
    part = part.strip().strip('`')
    m = re.match(r'^([a-z][a-z0-9_]*)\b(.*)$', part, re.S)
    if not m or m.group(1) in KW_NOT_COL:
        return None
    t = parse_typed_span(part)
    if t:
        t['source'] = source
        return t
    c = mk_col(m.group(1), infer_type(m.group(1)), None, None, m.group(2).strip()[:160], False, source)
    c['type_inferred'] = True
    return c


def parse_prose_relaxed(text):
    cols, seen = [], set()
    spans = [(m.start(), m.end(), m.group(1)) for m in RE_SPAN.finditer(text)]
    runs, cur = [], []
    for (a, b, sp) in spans:
        if cur and re.fullmatch(r'\s*(?:\([^()`]{0,40}\))?\s*(?:,|;|/|\band\b|,\s*and)?\s*(?:\([^()`]{0,40}\))?\s*', text[cur[-1][1]:a]):
            cur.append((a, b, sp))
            continue
        if cur:
            runs.append(cur)
        cur = [(a, b, sp)]
    if cur:
        runs.append(cur)
    for run in runs:
        bare = [sp for (_, _, sp) in run if RE_IDENT.match(sp) and sp not in KW_NOT_COL]
        if len(bare) >= 2 and (sum(1 for x in bare if COLISH.search(x) or x in ('id', 'workspace_id')) >= 2 or len(bare) >= 3):
            for x in bare:
                if x not in seen and x not in ('true', 'false', 'null', 'none'):
                    seen.add(x)
                    c = mk_col(x, infer_type(x), None, None, '', False, 'prose')
                    c['type_inferred'] = True
                    cols.append(c)
    for (_, _, sp) in spans:
        if ',' in sp and not sp.startswith('(') and not sp.startswith('{'):
            parts = split_top(sp)
            if len(parts) >= 3 and all(re.match(r'^[a-z][a-z0-9_]*(\s|$|\()', x) for x in parts):
                for x in parts:
                    c = parse_part_as_col(x)
                    if c and c['name'] not in seen and c['name'] not in KW_NOT_COL:
                        seen.add(c['name'])
                        cols.append(c)
    for m in re.finditer(r'(?i)\b(?:measures?|columns?)\b\s*:\s*((?:`[^`]+`[\s,;/]*(?:and\s+)?)+)', text):
        for sp in RE_SPAN.findall(m.group(1)):
            if RE_IDENT.match(sp) and sp not in seen:
                seen.add(sp)
                c = mk_col(sp, infer_type(sp), None, None, '', False, 'prose')
                c['type_inferred'] = True
                cols.append(c)
            else:
                c = parse_typed_span(sp)
                if c and c['name'] not in seen:
                    seen.add(c['name'])
                    cols.append(c)
    return cols


RE_SIG = re.compile(r'`([a-z][a-z0-9_]*)\(((?:[^()`]|\([^()]*\))*)\)`')


def sig_columns(inner):
    parts = split_top(inner)
    cols = []
    for x in parts:
        c = parse_part_as_col(x.replace('PK', ' PK'), 'signature')
        if c is None:
            return None
        cols.append(c)
    return cols


def parse_sql_create(content):
    """Yield dicts for each CREATE TABLE in a SQL code block."""
    out = []
    for m in re.finditer(r'CREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF NOT EXISTS\s+)?([\w\.]+)\s*\(', content, re.I):
        name = m.group(1)
        body, end = balanced(content, m.end() - 1)
        if body is None:
            continue
        cols, cons = [], []
        for item in split_top(re.sub(r'--[^\n]*', '', body)):
            low = item.lower()
            if re.match(r'(primary key|unique|check|foreign key|constraint|exclude)\b', low):
                cons.append(item)
                continue
            mm = re.match(r'^"?([a-z][a-z0-9_]*)"?\s+([A-Za-z_][A-Za-z0-9_]*(?:\s*\([^)]*\))?(?:\[\])?)(.*)$', item, re.S)
            if not mm:
                continue
            nm, ty, rest = mm.groups()
            rest = re.sub(r'\s+', ' ', rest)
            pk = bool(re.search(r'primary key', rest, re.I))
            nullable = False if (re.search(r'not null', rest, re.I) or pk) else True
            dm = re.search(r'\bdefault\s+(.+?)(?=\s+(?:check|not null|null|references|unique|primary|generated|constraint)\b|$)', rest, re.I)
            c = mk_col(nm, ty.strip(), nullable, dm.group(1).strip() if dm else None, '', pk, 'sql')
            ref = re.search(r'references\s+([\w\.]+)\s*(?:\(([^)]*)\))?', rest, re.I)
            if ref:
                c['_sqlref'] = (ref.group(1), ref.group(2))
            ck = re.search(r'\bcheck\s*\((.*)\)', rest, re.I)
            if ck:
                c['check'] = ck.group(1)[:200]
            cols.append(c)
        out.append({'name': name, 'cols': cols, 'constraints': cons,
                    'tail': content[end:end + 120]})
    return out


# ----------------------------------------------------------------------------------------------
# Text analysis (constraints, indexes, events, ...)
# ----------------------------------------------------------------------------------------------
IDX_METHODS = ('gin', 'gist', 'brin', 'hnsw', 'hash', 'btree', 'ivfflat', 'spgist')


def parse_index_span(span, prev_text='', purpose=''):
    s = span.strip()
    kind_unique = bool(re.search(r'(?i)\bunique\b[^`]{0,12}$', prev_text)) or bool(re.match(r'(?i)unique\b', s))
    s2 = re.sub(r'(?i)^create\s+(unique\s+)?index\s+(concurrently\s+)?(if not exists\s+)?', '', s)
    if re.match(r'(?i)^create', s):
        kind_unique = kind_unique or bool(re.match(r'(?i)^create\s+unique', s))
    name = None
    m = re.match(r'^((?:ix|uq|idx|uix)_[a-z0-9_]+)\s*', s2)
    if m:
        name = m.group(1)
        s2 = s2[m.end():]
    s2 = re.sub(r'(?i)^on\s+[\w\.]+\s*', '', s2)
    s2 = re.sub(r'(?i)^unique\s*', '', s2)
    method = None
    mm = re.match(r'(?i)^(?:using\s+)?(' + '|'.join(IDX_METHODS) + r')\b\s*', s2)
    if mm:
        method = mm.group(1).lower()
        s2 = s2[mm.end():]
    if not s2.startswith('('):
        um = re.match(r'(?i)^using\s+(\w+)\s*', s2)
        if um:
            method = um.group(1).lower()
            s2 = s2[um.end():]
    if not s2.startswith('('):
        return None
    inner, end = balanced(s2, 0)
    if inner is None:
        return None
    cols = [re.sub(r'\s+', ' ', c).strip() for c in split_top(inner)]
    rest = s2[end:].strip()
    where = None
    wm = re.search(r'(?i)\bwhere\b\s*(.*)$', rest)
    if wm:
        where = wm.group(1).strip().rstrip(';')
    inc = re.search(r'(?i)\binclude\s*\(([^)]*)\)', rest)
    r = {'name': name, 'columns': cols, 'predicate': where, 'unique': kind_unique, 'method': method,
         'purpose': purpose.strip()[:240]}
    if inc:
        r['include'] = cols_list(inc.group(1))
    return r


def parse_purpose_after(text, a, b_next):
    seg = text[a:b_next]
    seg = re.sub(r'^\s*(?::|-|—|;|,|\.)+\s*', '', seg)
    seg = re.sub(r'\s*(?:;|,)?\s*(?:and|or)?\s*$', '', seg)
    seg = re.sub(r'^\(([^()]*)\)\s*', r'\1', seg)
    return re.sub(r'\s+', ' ', seg).strip(' .;:,')[:200]


def extract_indexes_from_lines(lines):
    """lines: list of (lineno, text). Returns list of index dicts."""
    out = []
    in_list = False
    for n, ln in lines:
        stripped = ln.strip()
        seg = None
        if re.match(r'^\s*(?:Indexes?|Indices)\b[^`\n]*:\s*$', ln):
            in_list = True
            continue
        bullet = re.match(r'^\s*(?:\d+\.|[-*])\s+`', ln)
        if in_list and (bullet or stripped.startswith('`')):
            seg = ln
        elif in_list and not stripped:
            in_list = False
        elif in_list and not bullet:
            in_list = False
        if seg is None:
            m = re.search(r'(?i)\b(?:non-?unique |partial |unique |gin |hnsw |extra |additional |covering )?(?:Index(?:es)?|Indices)\b(?:\s*\([^)]*\))?\s*(?:[:`]|\s+`)', ln)
            if m:
                seg = ln[m.start():]
            elif re.match(r'^\s*(?:\d+\.|[-*])\s+`(?:ix_|uq_|uix_)', ln) or re.match(r'^\s*`(?:ix_|uq_)', ln):
                seg = ln
            elif re.match(r'^\s*(?:\d+\.|[-*])\s+`\(', ln) and in_list:
                seg = ln
        if seg is None:
            continue
        cut = re.search(r'\b(RLS\b|Events?:|Retention\b|Permissions?:|Atoms?:|Constraints?:|Partition|Idempotency|Authz:)', seg[8:])
        if cut:
            seg = seg[:cut.start() + 8]
        spans = [(m.start(), m.end(), m.group(1)) for m in RE_SPAN.finditer(seg)]
        cand = []
        for (a, b, s) in spans:
            ss = s.strip()
            if re.match(r'^\(', ss) or re.match(r'(?i)^(?:ix|uq|idx|uix)_[a-z0-9_]+\b', ss) or re.match(r'(?i)^(unique|create|' + '|'.join(IDX_METHODS) + r')\b', ss) and '(' in ss:
                cand.append((a, b, ss))
        for k, (a, b, ss) in enumerate(cand):
            nxt = cand[k + 1][0] if k + 1 < len(cand) else len(seg)
            # purpose: text until next candidate (strip other plain spans)
            ptxt = parse_purpose_after(seg, b, nxt)
            r = parse_index_span(ss, seg[max(0, a - 20):a], ptxt)
            if r:
                r['line'] = n
                out.append(r)
    return out


def dedupe_idx(idxs):
    seen, out = set(), []
    for i in idxs:
        key = (tuple(c.lower() for c in i['columns']), (i.get('predicate') or '').lower(), bool(i['unique']))
        if key in seen:
            for o in out:
                if (tuple(c.lower() for c in o['columns']), (o.get('predicate') or '').lower(), bool(o['unique'])) == key:
                    if not o.get('purpose') and i.get('purpose'):
                        o['purpose'] = i['purpose']
                    if not o.get('name') and i.get('name'):
                        o['name'] = i['name']
            continue
        seen.add(key)
        out.append(i)
    return out


def find_all_balanced(text, pattern, group_start_char='('):
    res = []
    for m in re.finditer(pattern, text):
        i = m.end()
        while i < len(text) and text[i] in ' `':
            i += 1
        if i < len(text) and text[i] == '(':
            inner, end = balanced(text, i)
            if inner is not None:
                res.append((m, inner, end))
    return res


def extract_uniques(text):
    out = []
    for m, inner, end in find_all_balanced(text, r'(?i)\bunique\b(?:\s+(?:partial\s+)?index)?'):
        cols = [re.sub(r'\s+', ' ', c) for c in split_top(inner)]
        if not cols or any(len(c) > 90 for c in cols):
            continue
        tail = text[end:end + 160].lstrip('` ')
        pred = None
        wm = re.match(r'(?i)where\s+(.*?)(?=[`;]|\.\s|\.$|\s\(|$)', tail)
        if wm:
            pred = wm.group(1).strip()
        out.append({'columns': cols, 'predicate': pred})
    for m in re.finditer(r'(?i)\bpartial unique\s+`\(([^`]*)\)\s*(?:WHERE\s+([^`]*))?`', text):
        cols = split_top(m.group(1))
        out.append({'columns': [c.strip() for c in cols], 'predicate': (m.group(2) or '').strip() or None})
    seen, res = set(), []
    for u in out:
        k = (tuple(c.lower() for c in u['columns']), (u['predicate'] or '').lower())
        if k not in seen:
            seen.add(k)
            res.append(u)
    return res


def extract_checks(text):
    out = []
    for m, inner, end in find_all_balanced(text, r'(?i)\bCHECK\b'):
        out.append(re.sub(r'\s+', ' ', inner)[:300])
    # shorthand: check in ('a','b')  /  check in (`a`,`b`)
    seen, res = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            res.append(c)
    return res


def extract_pk(text):
    m = re.search(r'\bPK\s*`?\s*\(([^)]*)\)', text)
    if m:
        return cols_list(m.group(1))
    m = re.search(r'(?i)\bprimary key\s*`?\s*\(([^)]*)\)', text)
    if m:
        return cols_list(m.group(1))
    return None


ON_DELETE = re.compile(r'(?i)(?:ON DELETE\s+)?(CASCADE|RESTRICT|SET NULL(?:\s*\([^)]*\))?|SET DEFAULT|NO ACTION)')


def extract_composite_fks(text):
    out = []
    for m in re.finditer(r'\(\s*([a-z_][\w]*(?:\s*,\s*[a-z_]\w*)*)\s*\)\s*`?\s*(?:->|→|(?i:references))\s*`?([a-z_][\w\.]*)`?\s*(?:\(\s*([^)]*)\))?', text):
        cols = cols_list(m.group(1))
        tgt = m.group(2)
        rc = cols_list(m.group(3)) if m.group(3) else None
        od = ON_DELETE.search(text[m.end():m.end() + 60])
        out.append({'columns': cols, 'target': tgt, 'ref_columns': rc, 'explicit': True, 'on_delete': od.group(1).upper() if od and 'ON DELETE' in text[m.end():m.end() + 60].upper() else (od.group(1).upper() if od and od.start() < 4 else None)})
    return out


SQL_TYPE_WORDS = {'text', 'jsonb', 'json', 'uuid', 'int', 'integer', 'bigint', 'boolean', 'bool', 'timestamptz', 'date', 'numeric', 'bytea', 'citext'}


def extract_single_arrow_fks(text):
    out = []
    for m in re.finditer(r'`([a-z_][a-z0-9_]*)\s*(?:->|→)\s*([a-z_][\w\.]*)\s*\(([^)]*)\)`', text):
        out.append({'columns': [m.group(1)], 'target': m.group(2), 'ref_columns': cols_list(m.group(3)), 'on_delete': None, 'explicit': True})
    for m in re.finditer(r'(?<![\w`])([a-z_][a-z0-9_]*)\s*(?:->|→)\s*`?([a-z_][\w]*)\s*\(([^)]*)\)', text):
        if not any(o['columns'] == [m.group(1)] and o['target'] == m.group(2) for o in out):
            out.append({'columns': [m.group(1)], 'target': m.group(2), 'ref_columns': cols_list(m.group(3)), 'on_delete': None, 'explicit': True})
    return out


def extract_events_atoms(text):
    events, atoms = [], []

    def tokens(seg):
        res = []
        for s in RE_SPAN.findall(seg):
            s = s.strip()
            if re.match(r'^[a-z][a-z0-9_]*(\.[a-z0-9_<>*\-]+)+(\|[a-z0-9_]+)*$', s):
                if '|' in s:
                    head, *alts = s.split('|')
                    pre = head.rsplit('.', 1)[0]
                    res.append(head)
                    for a in alts:
                        res.append(pre + '.' + a)
                else:
                    res.append(s)
        return res
    for line in text.split('\n'):
        marks = [(m.start(), m.group(0)) for m in re.finditer(
            r'(?i)\bEvents?\b\s*(?:\([^)]*\))?\s*:|\bPermission atoms?\b\s*(?:\([^)]*\))?\s*:|\bPermissions?\b\s*(?:\([^)]*\))?\s*:|\bAtoms?\b\s*(?:\([^)]*\))?\s*:|\bPermissions?\b(?=\s+`)|\bRLS\b|\bRetention\b|\bIndex(?:es)?\b|\bRule\b:', line)]
        for k, (pos, label) in enumerate(marks):
            end = marks[k + 1][0] if k + 1 < len(marks) else len(line)
            seg = line[pos:end]
            ll = label.lower()
            if ll.startswith('event'):
                events += tokens(seg)
            elif ll.startswith('permission') or ll.startswith('atom'):
                atoms += tokens(seg)
    return list(OrderedDict.fromkeys(events)), list(OrderedDict.fromkeys(atoms))


def extract_sentence(text, pattern, limit=420):
    out = []
    for m in re.finditer(pattern, text):
        s = text[m.start():m.start() + limit * 2]
        s = re.split(r'(?<=[a-z0-9\)`])\.\s+(?=[A-Z`])|\n\n', s)[0]
        out.append(re.sub(r'\s+', ' ', s).strip()[:limit])
    return list(OrderedDict.fromkeys(out))


# ----------------------------------------------------------------------------------------------
# Phase 2: block scan per section
# ----------------------------------------------------------------------------------------------
class Block:
    def __init__(self, name, line):
        self.name = name
        self.line = line
        self.text = []        # (lineno, str)
        self.coltables = []   # (header, rows)
        self.idxrows = []
        self.fkrows = []
        self.sql = []         # parsed create tables
        self.fences = []
        self.marker_inline = ''
        self.is_marker = False
        self.macros = set()


def classify_table(header_cells):
    h = [c.lower().replace('`', '').strip() for c in header_cells]
    if not h:
        return 'other'
    first = h[0]
    if first in ('column', 'columns', 'name', 'field', 'col', 'column(s)', 'column name'):
        if any(x == 'type' or x.startswith('type') for x in h[1:]) or any(x.startswith('null') for x in h[1:]):
            return 'columns'
        if any(x.startswith('target') or x.startswith('references') or x.startswith('on delete') for x in h[1:]):
            return 'fk'
        return 'other'
    if first in ('index', 'indexes', 'index name'):
        return 'index'
    return 'other'


def scan_section(sec, global_names):
    if getattr(sec, 'fixpass', False):
        return sec
    body = sec.body
    cands = sec.cands
    blocks = sec.blocks
    for c in cands:
        blocks[c] = Block(c, sec.line)
    cur = cands[0] if len(cands) == 1 else None
    i = 0
    n = len(body)
    while i < n:
        ln, raw = body[i]
        st = raw.strip()
        # fenced code
        if st.startswith('```'):
            lang = st[3:].strip().lower()
            j = i + 1
            buf = []
            while j < n and not body[j][1].strip().startswith('```'):
                buf.append(body[j][1])
                j += 1
            content = '\n'.join(buf)
            if lang in ('sql', 'pgsql', '') and re.search(r'CREATE\s+(UNLOGGED\s+)?TABLE', content, re.I):
                for t in parse_sql_create(content):
                    nm = t['name']
                    if nm not in blocks:
                        blocks[nm] = Block(nm, ln)
                    blocks[nm].sql.append(t)
            else:
                tgt = blocks.get(cur) if cur else None
                if tgt is not None:
                    tgt.fences.append((lang, ln, content))
                    tgt.text.append((ln, '[code:%s]' % lang))
                if 'CREATE INDEX' in content.upper() or 'CREATE UNIQUE INDEX' in content.upper():
                    for mm in re.finditer(r'(?is)CREATE\s+(UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF NOT EXISTS\s+)?(\w+)\s+ON\s+([\w\.]+)\s*(?:USING\s+(\w+)\s*)?\((.*?)\)\s*(?:INCLUDE\s*\([^)]*\))?\s*(?:WHERE\s+([^;]+))?;', content):
                        t = mm.group(3)
                        b = blocks.get(t)
                        if b is None and t in global_names:
                            b = blocks.setdefault(t, Block(t, ln))
                        if b is not None:
                            b.text.append((ln, '`CREATE %sINDEX %s ON %s (%s)%s`' % ('UNIQUE ' if mm.group(1) else '', mm.group(2), t, re.sub(r'\s+', ' ', mm.group(5)), (' WHERE ' + re.sub(r'\s+', ' ', mm.group(6))) if mm.group(6) else '')))
            i = j + 1
            continue
        # markdown table
        if is_row(raw) and i + 1 < n and is_sep(body[i + 1][1]):
            header = split_cells(raw)
            rows = []
            j = i + 2
            while j < n and is_row(body[j][1]):
                rows.append((body[j][0], split_cells(body[j][1])))
                j += 1
            kind = classify_table(header)
            tgt_name = cur if cur else (cands[0] if cands else None)
            if kind in ('columns', 'fk', 'index'):
                if tgt_name is None:
                    sec.pre.append((ln, '[orphan %s table]' % kind))
                else:
                    b = blocks.setdefault(tgt_name, Block(tgt_name, ln))
                    hl = [c.lower().replace('`', '').strip() for c in header]
                    if kind == 'columns':
                        b.coltables.append((hl, [r[1] for r in rows], ln))
                    elif kind == 'fk':
                        b.fkrows.append((hl, [r[1] for r in rows], ln))
                    else:
                        b.idxrows.append((hl, [r[1] for r in rows], ln))
                    if cur is None and len(cands) > 1:
                        sec.pre.append((ln, '[ambiguous %s table attached to %s]' % (kind, tgt_name)))
            else:
                tgt = blocks.get(cur) if cur else None
                for (rn, cells) in [(ln, header)] + rows:
                    (tgt.text if tgt is not None else sec.pre).append((rn, ' | '.join(cells)))
            i = j
            continue
        # marker line
        mkrs = find_markers(raw, cands)
        cur_prev = cur
        acc = []
        nxt = None
        for k in range(i + 1, min(i + 4, n)):
            if body[k][1].strip():
                nxt = body[k][1]
                break
        next_is_tbl = bool(nxt and is_row(nxt) and i + 2 < n)
        for idx_m, (nm, mpos) in enumerate(mkrs):
            if '.' in nm and nm.split('.')[0] not in ('control', 'reporting'):
                continue
            seg_end = mkrs[idx_m + 1][1] if idx_m + 1 < len(mkrs) else len(raw)
            seg = raw[mpos:seg_end]
            has_typed = len([x for x in RE_SPAN.findall(seg) if parse_typed_span(x)]) >= 2
            nostd = bool(re.search(r'no-std|\[std\]|\[actor\]', seg[:120]))
            if nm in cands or (next_is_tbl and nm not in global_names) or ((has_typed or nostd) and nm not in global_names):
                acc.append((nm, mpos, seg))
        if acc:
            first_pos = acc[0][1]
            if first_pos > 0 and cur_prev is not None and cur_prev in blocks:
                blocks[cur_prev].text.append((ln, raw[:first_pos]))
            elif first_pos > 0:
                sec.pre.append((ln, raw[:first_pos]))
            for (nm, mpos, seg) in acc:
                b = blocks.setdefault(nm, Block(nm, ln))
                b.is_marker = True
                b.line = ln if not b.text else b.line
                b.marker_inline = seg
                b.text.append((ln, seg))
                cur = nm
            i += 1
            continue
        # plain text
        if cur and cur in blocks:
            blocks[cur].text.append((ln, raw))
        else:
            sec.pre.append((ln, raw))
        i += 1
    return sec


# ----------------------------------------------------------------------------------------------
# Phase 3: build table dicts from blocks
# ----------------------------------------------------------------------------------------------
def fk_from_notes(colname, notes, tail=''):
    """Return list of fk dicts from a column notes cell."""
    out = []
    text = notes + ' ' + tail
    for f in extract_composite_fks(text):
        if colname in f['columns']:
            out.append(f)
    if out:
        return out
    for f in extract_single_arrow_fks(text):
        out.append(f)
    if out:
        return out
    m = re.search(r'(?:->|→)\s*`?([a-z_][\w]*)(?:\.([a-z_]+)|\(([^)]*)\))?', text)
    if m and (colname.endswith(('_id', '_key', '_code', '_ref')) or re.search(r'\bFK\b', text)):
        rc = [m.group(2)] if m.group(2) else (cols_list(m.group(3)) if m.group(3) else None)
        return [{'columns': [colname], 'target': m.group(1), 'ref_columns': rc, 'on_delete': None, 'explicit': bool(m.group(2) or m.group(3))}]
    low = text.lower()
    if 'logical ref' in low or 'no fk' in low or 'not a fk' in low or 'no foreign key' in low:
        return [{'columns': [colname], 'target': None, 'logical': True, 'ref_columns': None, 'on_delete': None}]
    m = re.search(r'(?i)\b(?:tenant |composite |nullable |soft |deferred )*FKs?\b\s*(?:to\s+|of\s+|->\s*)?`?(\(?[a-z_][\w ,]*\)?)?`?(?:\.([a-z_]+)|\(([^)]*)\))?', text)
    if m and re.search(r'(?i)\bFK\b', text):
        tg = None
        # explicit backticked target after FK
        m2 = re.search(r'(?i)\bFKs?\b[^`;,]{0,22}`([a-z_][a-z0-9_]*)(?:\.([a-z_]+)|\(([^)]*)\))?`?', text)
        if m2:
            tg = m2.group(1)
            rc = [m2.group(2)] if m2.group(2) else (cols_list(m2.group(3)) if m2.group(3) else None)
            od = ON_DELETE.search(text[m2.end():m2.end() + 40])
            conv = bool(re.search(r'(?i)\b(?:tenant|composite)\s+FK', text))
            r = {'columns': [colname], 'target': tg, 'ref_columns': rc, 'explicit': True, 'on_delete': od.group(1).upper() if od else None}
            if conv and not rc:
                r['by_convention'] = True
            return [r]
        m3 = re.search(r'(?i)\bFKs?\s+(?:to\s+)?([a-z_]+)\b', text)
        if m3 and m3.group(1) not in ('on', 'null', 'and', 'or', 'part', 'to', 'by', 'in', 'is', 'of', 'the', 'a', 'with', 'when', 'only', 'cascade', 'set', 'restrict', 'no', 'composite', 'tenant', 'logical', 'deferred', 'nullable', 'soft'):
            return [{'columns': [colname], 'target': m3.group(1), 'ref_columns': None, 'on_delete': None}]
        return [{'columns': [colname], 'target': None, 'ref_columns': None, 'on_delete': None, 'unresolved': True}]
    m = re.search(r'`(\d\d)\s+([a-z_][a-z0-9_]*)`', text)
    if m and re.search(r'(?i)\bFK\b|\bref', text):
        return [{'columns': [colname], 'target': m.group(2), 'ref_columns': None, 'on_delete': None}]
    return []


def build_table(sec, b, file_meta, ref_only, owned_by):
    num, dkey, fname, dname = file_meta
    cols, macros = [], set()
    flags = []
    for (hl, rows, ln) in b.coltables:
        c, mac = parse_columns_table(hl, rows)
        cols += c
        macros |= mac
    for t in b.sql:
        for c in t['cols']:
            cols.append(c)
    sql_constraints = [x for t in b.sql for x in t['constraints']]
    alltext = '\n'.join(t for _, t in b.text)
    mk_text = b.marker_inline
    jsonish = sec.level >= 4 and re.search(r'(?i)\bJSONB?\b|schema|payload|\bexample\b|`v\s*[:=]', sec.heading) and not b.is_marker
    if not cols and not jsonish:
        pc = parse_prose_columns(alltext)
        if len(pc) < 2:
            seen_n = {c['name'] for c in pc}
            for c in parse_prose_relaxed(alltext):
                if c['name'] not in seen_n:
                    pc.append(c)
                    seen_n.add(c['name'])
            if pc:
                flags.append('columns-relaxed-prose')
        if pc:
            cols = pc
            flags.append('columns-from-prose')
    # macros in prose
    for k in ('std', 'actor', 'soft', 'ver', 'origin'):
        if re.search(r'\[' + k + r'\]', alltext[:900] + sec.heading + ' ' + mk_text):
            macros.add(k)
    if num == '06' and re.search(r'\bSTD\b', sec.heading + ' ' + alltext[:200]):
        macros.add('std')
    if num == '05' and 'no-std' not in mk_text and 'no-std' not in alltext[:500] and 'no-std' not in sec.heading:
        macros.add('std')
    if 'no-std' in mk_text or 'no-std' in alltext[:400]:
        macros.discard('std')
    # de-duplicate by name (first wins)
    seen, ucols = set(), []
    for c in cols:
        if c['name'] in seen:
            continue
        seen.add(c['name'])
        ucols.append(c)
    cols = ucols
    names = {c['name'] for c in cols}
    if 'std' in macros:
        for nm in STD_BY_DOMAIN[num]:
            if nm not in names:
                ty, nl, df = STD_COLS[nm]
                c = mk_col(nm, ty, nl, df, 'standard column (macro)', nm == 'id', 'macro')
                if nm == 'id' or nm == 'workspace_id':
                    cols.insert(0 if nm == 'id' else min(1, len(cols)), c)
                else:
                    cols.append(c)
                names.add(nm)
    for k in ('ver', 'soft', 'actor', 'origin'):
        if k in macros:
            for (nm, ty, nl, df) in MACROS[k]:
                if nm not in names:
                    cols.append(mk_col(nm, ty, nl, df, 'macro [%s]' % k, False, 'macro'))
                    names.add(nm)
    return cols, macros, flags, alltext, sql_constraints


def make_table(sec, b, file_meta, ref_only, owner_hint, hdr_tags):
    num, dkey, fname, dname = file_meta
    cols, macros, flags, alltext, sqlcons = build_table(sec, b, file_meta, ref_only, owner_hint)
    full = alltext + '\n' + '\n'.join(sqlcons)
    t = OrderedDict()
    t['name'] = b.name
    t['domain'] = dkey
    t['domain_num'] = num
    t['source'] = {'file': fname, 'line': b.line if b.is_marker else sec.line, 'heading_line': sec.line,
                   'anchor': sec.anchor, 'heading': sec.heading,
                   'section': (re.match(r'^\s*(\d+[a-z]?(?:\.\d+[a-z]?)*)', sec.heading) or [None, None])[1]}
    t['ref_only'] = ref_only
    t['owner_hint'] = owner_hint
    t['purpose'] = ''
    pm = re.search(r'(?:Purpose|purpose)\s*:\s*(.+)', alltext)
    if pm:
        t['purpose'] = first_sentence(pm.group(1))
    else:
        for _, ln in b.text:
            s = ln.strip()
            if s and not s.startswith(('|', '```', '[code', '>', '#', '- ')) and not RE_MARKER.match(ln) or (s and b.is_marker and ln == b.text[0][1]):
                s2 = re.sub(r'^`[^`]+`\s*(\[[^\]]*\]|\([^)]*\))*\s*:?\s*', '', s)
                if len(s2) > 12 and s2.count('`') <= 6:
                    t['purpose'] = first_sentence(s2)
                    break
    t['columns'] = cols
    t['_text'] = alltext
    t['_full'] = full
    t['_macros'] = sorted(macros)
    t['flags'] = flags
    t['_b'] = b
    t['_hdr_tags'] = hdr_tags
    return t


def finalize_table(t, tenant_names):
    """Analyse text of a table: pk, uniques, checks, fks, indexes, events, atoms, notes, tags."""
    b = t.pop('_b')
    text = t.pop('_text')
    full = t.pop('_full')
    macros = t.pop('_macros')
    hdr = t.pop('_hdr_tags')
    cols = t['columns']
    colmap = {c['name']: c for c in cols}
    # --- PK
    pk = [c['name'] for c in cols if c['is_pk']]
    tpk = extract_pk(full)
    if not tpk:
        for c in cols:
            mm = re.search(r'\bPK\s*`?\s*\(([^)]*)\)', c.get('notes') or '')
            if mm:
                tpk = cols_list(mm.group(1))
                break
    if tpk and pk and not all(x in colmap for x in tpk):
        tpk = None  # a `PK(...)` sentence about another table (e.g. a join table described inside this section)
    if tpk and not all(x in colmap for x in tpk) and all(RE_IDENT.match(x) for x in tpk) and len(tpk) <= 6:
        for x in tpk:
            if x not in colmap:
                c = mk_col(x, infer_type(x), False, None, 'primary key column (named in PK list)', True, 'pk')
                c['type_inferred'] = True
                cols.append(c)
                colmap[x] = c
    if tpk and all(x in colmap for x in tpk):
        pk = tpk
    elif tpk and not pk:
        pk = [x for x in tpk if x in colmap] or pk
    for sqlc in [x for tt in b.sql for x in tt['constraints']]:
        m = re.match(r'(?i)primary key\s*\(([^)]*)\)', sqlc.strip())
        if m:
            pk = cols_list(m.group(1))
    t['pk_inferred'] = False
    if not pk and 'id' in colmap:
        pk = ['id']
        t['pk_inferred'] = True
    t['pk'] = pk
    for c in cols:
        if c['name'] in pk:
            c['is_pk'] = True
            if c['nullable'] is None:
                c['nullable'] = False
    # --- unique / checks
    uniques = extract_uniques(full)
    checks = extract_checks(full)
    for c in cols:
        if c.get('check'):
            checks.append(('%s: %s' % (c['name'], c['check']))[:300])
    t['unique'] = uniques
    t['checks'] = list(OrderedDict.fromkeys(checks))
    # --- FKs
    fks = []
    hasws = 'workspace_id' in colmap or any(len(f['columns']) > 1 and f['columns'][0] == 'workspace_id' for f in extract_composite_fks(full))
    for f in extract_composite_fks(full):
        fks.append(f)
    for f in extract_single_arrow_fks(full):
        fks.append(f)
    # column-level
    for c in cols:
        for f in fk_from_notes(c['name'], c['notes'], c.get('_tail', '') if c['source'] == 'prose' else ''):
            if c['source'] == 'prose':
                f['explicit'] = False
            fks.append(f)
        if c.get('_sqlref'):
            tg, rc = c['_sqlref']
            fks.append({'columns': [c['name']], 'target': tg, 'ref_columns': cols_list(rc) if rc else None, 'on_delete': None, 'explicit': True})
    for sqlc in [x for tt in b.sql for x in tt['constraints']]:
        m = re.match(r'(?is)(?:constraint\s+\w+\s+)?foreign key\s*\(([^)]*)\)\s*references\s+([\w\.]+)\s*(?:\(([^)]*)\))?(.*)', sqlc.strip())
        if m:
            od = ON_DELETE.search(m.group(4) or '')
            fks.append({'columns': cols_list(m.group(1)), 'target': m.group(2), 'ref_columns': cols_list(m.group(3)) if m.group(3) else None, 'on_delete': od.group(1).upper() if od else None, 'explicit': True})
    # FK tables (Column | Target | ON DELETE)
    for (hl, rows, ln) in b.fkrows:
        ti = next((i for i, h in enumerate(hl) if h.startswith(('target', 'references'))), 1)
        di = next((i for i, h in enumerate(hl) if h.startswith('on delete')), None)
        for cells in rows:
            if len(cells) <= ti:
                continue
            cl = cols_list(re.sub(r'`', '', cells[0]))
            spans = RE_SPAN.findall(cells[ti])
            tg = None
            rc = None
            for s in spans:
                mm = re.match(r'^([a-z_][a-z0-9_]*)(?:\(([^)]*)\))?', s.strip())
                if mm and RE_IDENT.match(mm.group(1)):
                    tg = mm.group(1)
                    rc = cols_list(mm.group(2)) if mm.group(2) else None
                    break
            if tg:
                od = ON_DELETE.search(cells[di]) if di is not None and di < len(cells) else None
                for cn in [c for c in cl if RE_IDENT.match(c)]:
                    if rc and len(rc) == 2 and rc[0] == 'workspace_id':
                        fks.append({'columns': ['workspace_id', cn], 'target': tg, 'ref_columns': rc, 'explicit': True,
                                    'on_delete': od.group(1).upper() if od else None})
                    else:
                        fks.append({'columns': [cn], 'target': tg, 'ref_columns': rc, 'explicit': True, 'by_convention': True,
                                    'on_delete': od.group(1).upper() if od else None})
    # normalise + dedupe on (non-workspace columns, target); prefer the composite form
    norm = OrderedDict()
    for f in fks:
        if f.get('target') is None and not f.get('logical') and not f.get('unresolved'):
            continue
        cl = [x for x in f['columns'] if x]
        if not cl:
            continue
        tg = f.get('target')
        if tg and '.' in tg and tg.split('.')[0] not in ('control', 'reporting'):
            parts = tg.split('.')
            tg = parts[0]
            if not f.get('ref_columns') and len(parts) > 1:
                f['ref_columns'] = [parts[1]]
        if tg:
            tg = tg.strip('`')
        key = (tuple(x for x in cl if x != 'workspace_id') or tuple(cl), tg)
        f2 = dict(f)
        f2['columns'] = cl
        f2['target'] = tg
        if key in norm:
            o = norm[key]
            if len(f2['columns']) > len(o['columns']):
                for k in ('on_delete',):
                    if not f2.get(k) and o.get(k):
                        f2[k] = o[k]
                f2['explicit'] = f2.get('explicit') or o.get('explicit')
                f2.pop('by_convention', None) if f2['columns'][0] == 'workspace_id' else None
                norm[key] = f2
            else:
                for k in ('ref_columns', 'on_delete'):
                    if not o.get(k) and f2.get(k):
                        o[k] = f2[k]
                o['explicit'] = o.get('explicit') or f2.get('explicit')
                o['by_convention'] = o.get('by_convention') or f2.get('by_convention')
            continue
        norm[key] = f2
    fklist = []
    for (cl_key, tg), f in norm.items():
        cl = f['columns']
        if f.get('unresolved') and not tg:
            continue
        if f.get('logical') and not tg:
            continue
        composite = len(cl) > 1
        f['composite'] = composite
        f['tenant'] = bool(composite and cl[0] == 'workspace_id')
        f['kind'] = 'tenant' if f['tenant'] else ('composite' if composite else 'fk')
        f.pop('from_fk_table', None)
        f.pop('unresolved', None)
        if f.get('on_delete'):
            f['on_delete'] = re.sub(r'\s*\(.*\)', '', f['on_delete']).upper().strip()
        fklist.append(f)
    t['fks'] = fklist
    ws_evidence = (not hasws) and (any('workspace_id' in (x['columns'] or []) for x in extract_indexes_from_lines(b.text)) or any('workspace_id' in u['columns'] for u in uniques) or 'workspace_id' in pk)
    if ws_evidence:
        hasws = True
    if hasws and 'workspace_id' not in colmap and 'no-std' not in text[:500] and t['domain_num'] != '03' or (hasws and 'workspace_id' not in colmap and ws_evidence):
        c = mk_col('workspace_id', 'uuid', False, None, 'tenant key (inferred from constraints/indexes naming workspace_id)', False, 'inferred')
        c['type_inferred'] = True
        cols.insert(1 if cols and cols[0]['name'] == 'id' else 0, c)
        colmap['workspace_id'] = c
    for f in fklist:
        if len(f['columns']) > 1 and f['columns'][0] == 'workspace_id' and 'columns-from-prose' in t['flags']:
            for cn in f['columns']:
                if cn not in colmap and RE_IDENT.match(cn):
                    c = mk_col(cn, infer_type(cn), None, None, 'named in a composite FK', False, 'fk')
                    c['type_inferred'] = True
                    cols.append(c)
                    colmap[cn] = c
    # polymorphic columns
    poly = []
    for c in cols:
        nm = c['name']
        if nm.endswith('_type') and nm != 'created_by_type' or nm.endswith('_by_type'):
            pre = nm[:-5]
            idc = pre + '_id'
            if idc in colmap and not any(idc in f['columns'] for f in fklist):
                vals = [a or b2 for a, b2 in RE_ENUMVAL.findall(c['notes'])]
                vals = [v for v in vals if re.match(r'^[a-z][a-z0-9_]*$', v)]
                poly.append({'type_column': nm, 'id_column': idc, 'values': vals[:40],
                             'note': (colmap[idc]['notes'] or '')[:200]})
    t['polymorphic'] = poly
    # --- indexes
    idx = []
    for (hl, rows, ln) in b.idxrows:
        for cells in rows:
            if not cells:
                continue
            spans = RE_SPAN.findall(cells[0])
            sp = spans[0] if spans else cells[0]
            r = parse_index_span(sp, '', cells[1] if len(cells) > 1 else '')
            if r:
                r['line'] = ln
                idx.append(r)
    lines_for_idx = [(n, s) for n, s in b.text]
    idx += extract_indexes_from_lines(lines_for_idx)
    for tt in b.sql:
        pass
    t['indexes'] = dedupe_idx(idx)
    for i in t['indexes']:
        i.pop('line', None)
    # --- events / atoms
    ev, at = extract_events_atoms(text)
    t['events'] = ev
    t['atoms'] = at
    # --- notes
    t['rls'] = {'mode': None, 'note': None}
    rn = extract_sentence(text, r'\bRLS\b(?!-STD)(?:\s*(?:note|summary))?\s*[:\(\s]')
    if rn:
        t['rls']['note'] = rn[0]
    low = text.lower() + ' ' + ' '.join(hdr).lower()
    mode = None
    if 'sys-only' in low or 'sys only' in low:
        mode = 'system-only'
    elif 'inst-ro' in low:
        mode = 'instance-readonly'
    elif 'rls-std' in low or 'rls standard' in low or 'tenant_isolation' in low or re.search(r'rls[:\s]+(?:tenant|std)', low) or 'ws_isolation' in low:
        mode = 'tenant'
    elif re.search(r'\brls\b', low) and hasws:
        mode = 'tenant-custom'
    elif hasws:
        mode = 'tenant'
        t['rls']['inferred'] = True
    else:
        mode = 'none'
    t['rls']['mode'] = mode
    part = extract_sentence(text, r'(?i)(?:range-)?partitioned (?:by|monthly|daily)|\bpartitions? (?:are |is )?(?:pre-created|dropped|horizon|managed)|PART-[MD]\b|\bmonthly partitions?|\bdaily partitions?|partition key')
    htxt = ' '.join(hdr)
    if 'PART-M' in htxt:
        part.insert(0, 'PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at')
    elif 'PART-D' in htxt:
        part.insert(0, 'PART-D: range-partitioned by day on created_at; partitions pre-created 7 days ahead (06 section 0, 14.3)')
    t['partitioning'] = part[:3]
    ret = extract_sentence(text, r'\bRetention\b\s*[:\(]|\bRetention (?:policy|rule)\b|\bPurged? (?:by|after)\b|\bsoft[- ]delete(?:d)?\b[^.]{0,40}\bpurge')
    t['retention'] = ret[:3]
    # jsonb
    jb = []
    for c in cols:
        if re.match(r'^jsonb', c['type'], re.I) or (c['type'] or '').lower() == 'json':
            jb.append({'column': c['name'], 'notes': c['notes'], 'default': c['default'], 'nullable': c['nullable']})
    t['jsonb'] = jb
    t['_fences'] = b.fences
    # tags
    tags = set()
    htext = ' '.join(hdr)
    if re.search(r'PART-M|PART-D|range-partitioned|partitioned by', htext + ' ' + text):
        tags.add('partitioned')
    head_txt = ' '.join(x for _, x in b.text[:4]) + ' ' + t['purpose']
    if re.search(r'append-only|append only|immutable|never updated', head_txt, re.I) or re.search(r'append-only', htext, re.I):
        tags.add('append-only')
    if 'UNLOGGED' in htext or re.search(r'\bUNLOGGED\b', head_txt) or re.search(r'\bephemeral\b', htext, re.I):
        tags.add('ephemeral')
    if 'SYS-ONLY' in htext or mode == 'system-only':
        tags.add('system')
    if re.search(r'INST(?:-RO)?\b', htext) or re.search(r'instance-level|\(instance\)|instance table|instance-wide', htext + ' ' + head_txt, re.I):
        tags.add('instance-level')
    if re.search(r'audit', t['name']) or t['name'] in ('issue_events', 'planning_events', 'ban_events', 'billing_events', 'change_log'):
        tags.add('audit')
    t['tags'] = sorted(tags)
    return t


# ----------------------------------------------------------------------------------------------
# Main extraction
# ----------------------------------------------------------------------------------------------

def section_tier(sec, name):
    """`**Tier:** launch` or `**Tier:** launch (`a`, `b`); GA (`c`)` line of a section (round 3, DEC-4). None when untagged."""
    for ln, tx in sec.body:
        m = re.match(r'\*\*Tier:\*\*\s*(.*)$', tx.strip())
        if not m:
            continue
        txt = m.group(1)
        parts = re.findall(r'(launch|GA|later|cut until legal sign-off|cut)\s*\(([^)]*)\)', txt)
        if parts:
            for tier, names in parts:
                if '`%s`' % name in names:
                    return tier
            return None
        mm = re.match(r'(launch|GA|later|cut until legal sign-off|cut)\b', txt)
        return mm.group(1) if mm else None
    return None


def parse_fixpass(all_secs):
    """DB fix pass sections (end of each data-model file): ```ddl fences with one statement per line
    (ALTER TABLE .. ADD CONSTRAINT .. UNIQUE/FOREIGN KEY/CHECK, CREATE [UNIQUE] INDEX) are turned into the text syntax the
    table parsers already understand; markdown tables with columns Table | Column(s) | Kind | Decision | Reason record
    intentional unconstrained references. Returns (patches, decisions)."""
    patches = defaultdict(list)
    decisions = {}
    ddl_done = set()
    for fi, s in all_secs:
        if not getattr(s, 'fixpass', False):
            continue
        fences = list(s.fences)
        if fi not in ddl_done:
            ddl_done.add(fi)
            p = os.path.join(HERE, 'ddl', os.path.splitext(FILES[fi][2])[0] + '.sql')
            if os.path.exists(p):
                fences.append(('ddl', 0, open(p, encoding='utf-8').read()))
        for lang, ln0, content in fences:
            if lang not in ('ddl', 'sql'):
                continue
            for k, raw in enumerate(content.split('\n')):
                line = raw.strip()
                if not line or line.startswith('--'):
                    continue
                stmt, _, comment = line.partition(' -- ')
                stmt = stmt.strip().rstrip(';').strip()
                comment = comment.strip()
                ln = ln0 + 1 + k
                m = re.match(r'(?is)ALTER\s+TABLE\s+([\w\.]+)\s+ADD\s+(?:CONSTRAINT\s+\w+\s+)?UNIQUE\s*\(([^)]*)\)$', stmt)
                if m:
                    patches[m.group(1)].append((ln, 'Unique `(%s)`. %s' % (', '.join(cols_list(m.group(2))), comment)))
                    continue
                m = re.match(r'(?is)ALTER\s+TABLE\s+([\w\.]+)\s+ADD\s+(?:CONSTRAINT\s+\w+\s+)?FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([\w\.]+)\s*\(([^)]*)\)(.*)$', stmt)
                if m:
                    od = re.search(r'(?i)ON DELETE\s+(CASCADE|RESTRICT|SET NULL|SET DEFAULT|NO ACTION)', m.group(5) or '')
                    patches[m.group(1)].append((ln, 'FK `(%s) -> %s(%s)`%s. %s' % (', '.join(cols_list(m.group(2))), m.group(3), ', '.join(cols_list(m.group(4))), (' ON DELETE ' + od.group(1).upper()) if od else '', comment)))
                    continue
                m = re.match(r'(?is)ALTER\s+TABLE\s+([\w\.]+)\s+ADD\s+(?:CONSTRAINT\s+\w+\s+)?CHECK\s*(\(.*\))$', stmt)
                if m:
                    patches[m.group(1)].append((ln, 'CHECK %s. %s' % (m.group(2), comment)))
                    continue
                m = re.match(r'(?is)ALTER\s+TABLE\s+([\w\.]+)\s+ADD\s+PRIMARY\s+KEY\s*\(([^)]*)\)$', stmt)
                if m:
                    patches[m.group(1)].append((ln, 'PK `(%s)`. %s' % (', '.join(cols_list(m.group(2))), comment)))
                    continue
                m = re.match(r'(?is)CREATE\s+(UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF NOT EXISTS\s+)?(\w+)\s+ON\s+([\w\.]+)\s*(.*)$', stmt)
                if m:
                    uq = 'Partial unique ' if m.group(1) and re.search(r'(?i)\bwhere\b', m.group(4)) else ('Unique ' if m.group(1) else '')
                    body = re.sub(r'(?i)^using\s+(\w+)\s*', lambda x: '', m.group(4))
                    if m.group(1):
                        mm2 = re.match(r'(?is)\((.*)\)\s*(?:where\s+(.*))?$', body)
                        if mm2:
                            cl = ', '.join(split_top(mm2.group(1)))
                            patches[m.group(3)].append((ln, '%s`(%s)%s`. %s' % (uq or 'Unique ', cl, (' WHERE ' + mm2.group(2).strip()) if mm2.group(2) else '', comment)))
                            patches[m.group(3)].append((ln, 'Index `CREATE UNIQUE INDEX %s ON %s %s` : %s' % (m.group(2), m.group(3), m.group(4), comment)))
                            continue
                    patches[m.group(3)].append((ln, 'Index `CREATE INDEX %s ON %s %s` : %s' % (m.group(2), m.group(3), m.group(4), comment)))
                    continue
        for ln, tx in s.body:
            if not is_row(tx):
                continue
            cells = split_cells(tx)
            if len(cells) >= 5 and not is_sep(tx) and cells[0].lower().strip('` ') not in ('table', ''):
                kind = cells[2].strip('` ').lower()
                dec = cells[3].strip('` ').lower()
                if kind in ('polymorphic', 'inferred', 'unconstrained', 'plain-fk', 'retention', 'naming') and dec in ('fk', 'no-fk', 'unconstrained', 'polymorphic', 'default', 'keep'):
                    tb = cells[0].strip('` ')
                    for col in re.split(r'\s*[,/]\s*', cells[1].strip('` ')):
                        col = col.strip('` ')
                        if col:
                            decisions[(tb, col)] = {'kind': kind, 'decision': dec, 'reason': cells[4].strip(), 'line': ln}
    return patches, decisions


def main():
    report = []
    warnings = []
    all_secs = []
    mermaid_all = []
    file_lines = {}
    heading_count = {}
    claims = []
    for fi, (num, dkey, fname, dname) in enumerate(FILES):
        path = os.path.join(DM, fname)
        secs, merm, lines = read_sections(path, fi)
        file_lines[fname] = lines
        infix = False
        skipping = False
        for s in secs:
            if s.level == 2:
                skipping = bool(re.search(r'(?i)legal sign-off required', s.heading))
            if skipping:
                continue
            if s.level == 2 and re.match(r'(?i)^DB fix pass', s.heading):
                infix = True
            elif s.level == 2:
                infix = False
            s.fixpass = infix
            all_secs.append((fi, s))
        for ln, code in merm:
            mermaid_all.append((fname, ln, code))
        # claims "Covers N tables", "N tables"
        for n, l in enumerate(lines[:140], 1):
            mm = None
            for pat in (r'(?i)covers (\d+) tables', r'(?i)covered tables \((\d+)', r'(?i)\b(\d+) (?:new )?tables\b'):
                mm = re.search(pat, l)
                if mm:
                    break
            if mm:
                listed = len(set(x for x in RE_SPAN.findall(l) if RE_IDENT.match(x))) + len(set(x.strip() for sp in RE_SPAN.findall(l) if ',' in sp for x in sp.split(',') if RE_IDENT.match(x.strip())))
                claims.append({'file': fname, 'line': n, 'count': int(mm.group(1)), 'text': l.strip()[:200], 'listed_names': listed})
    ext_claims = []
    for ef in ('README-docs-index.md', 'PLAN-FOR-REVIEW.md', '11-data-model.md'):
        pth = os.path.join(HERE, '..', ef)
        if os.path.exists(pth):
            for n, l in enumerate(open(pth, encoding='utf-8').read().split('\n'), 1):
                m = re.search(r'\((\d+) tables\)|\b(\d+) tables\b', l)
                if m and ('data-model' in l or 'domain files' in l):
                    ext_claims.append({'file': ef, 'line': n, 'count': int(m.group(1) or m.group(2)), 'text': l.strip()[:160]})
    # parent resolution
    stack = []
    last_by_file = {}
    for fi, s in all_secs:
        key = fi
        st = last_by_file.setdefault(key, [])
        while st and st[-1].level >= s.level:
            st.pop()
        s.parent = st[-1] if st else None
        st.append(s)
    global_names = set()
    for fi, s in all_secs:
        for c in s.cands:
            global_names.add(c)
    for fi, s in all_secs:
        scan_section(s, global_names)
    fix_patches, fix_decisions = parse_fixpass(all_secs)
    fix_used = set()

    # heading counts (table headings: `name` in heading with numbering)
    hdr_re = re.compile(r'^\s*(\d+[a-z]?(?:\.\d+[a-z]?)*)\b')
    heading_names = defaultdict(list)
    for fi, s in all_secs:
        if s.cands and hdr_re.match(s.heading):
            for c in s.cands:
                heading_names[FILES[fi][0]].append(c)

    # build tables
    raw_tables = []
    ref_pat = re.compile(r'(?i)reference only|not defined here|reference-only|owned by (\d\d)|owner:\s*(\d\d)|\(owned by')
    for fi, s in all_secs:
        meta = FILES[fi]
        if not s.blocks:
            continue
        for name, b in s.blocks.items():
            has_cols = bool(b.coltables or b.sql)
            tags_h = re.findall(r'\(([A-Z][A-Z\-]+(?:[,\s]+[^)]*)?)\)', s.heading)
            hdr = [s.heading] + tags_h
            ref_only = False
            owner_hint = None
            hm = ref_pat.search(s.heading) if name in s.cands else None
            if hm:
                ref_only = bool(re.search(r'(?i)reference only|not defined here|reference-only', s.heading))
                owner_hint = hm.group(1) or hm.group(2)
                om = re.search(r'owned by (\d\d)', s.heading)
                if om:
                    owner_hint = om.group(1)
            t = make_table(s, b, meta, ref_only, owner_hint, hdr)
            t['_sec'] = s
            t['tier'] = section_tier(s, name)
            t['_has_cols'] = bool(t['columns'])
            t['_cand'] = name in s.cands
            raw_tables.append(t)

    sig_index = {}
    for fi, sx in all_secs:
        infence = False
        for ln, tx in sx.body:
            if tx.strip().startswith('```'):
                infence = not infence
                continue
            if infence:
                continue
            for m in RE_SIG.finditer(tx):
                nm = m.group(1)
                if nm in NON_TABLES or nm.startswith(('is_', 'has_')):
                    continue
                if re.search(r'(?i)function|definer|returns|\bview', tx) or nm.startswith(('kb_public_', 'draqen_')):
                    continue
                cl = sig_columns(m.group(2))
                if cl and len(cl) >= 3:
                    sig_index.setdefault(nm, []).append((fi, sx, ln, cl))
    have = {t['name'] for t in raw_tables if t['columns']}
    for t in raw_tables:
        if t['columns'] or t['name'] in NON_TABLES:
            continue
        if t['name'] in sig_index:
            fi, sx, ln, cl = sig_index[t['name']][0]
            t['columns'] = cl
            t['flags'].append('columns-from-signature')
            t['_b'].text.append((ln, 'signature at line %d' % ln))
        else:
            txt = ' '.join(x for _, x in t['_b'].text)
            sm = re.search(r'same shape as `([a-z_]+)`', txt)
            if sm and sm.group(1) in have:
                src = next(x for x in raw_tables if x['name'] == sm.group(1) and x['columns'])
                t['columns'] = [dict(c, source='derived', notes=c['notes']) for c in src['columns'] if c['name'] not in ('workspace_id', 'member_type')]
                t['flags'].append('columns-derived-from:' + sm.group(1))
    erd_nodes = set()
    for fname_, ln_, code_ in mermaid_all:
        for mm in re.finditer(r'^\s*([a-z_][a-z0-9_]*)\s+[|}o]{1,2}(?:--|\.\.)', code_, re.M):
            erd_nodes.add(mm.group(1))
    have = {t['name'] for t in raw_tables if t['columns']}
    for nm, lst in sig_index.items():
        if nm in have or nm in global_names or nm in NON_TABLES:
            continue
        fi, sx, ln, cl = lst[0]
        typed = sum(1 for c in cl if not c.get('type_inferred'))
        if typed >= 2 or nm in erd_nodes:
            b = Block(nm, ln)
            b.text = [(ln, sx.body[[l for l, _ in sx.body].index(ln)][1])]
            b.is_marker = True
            t = make_table(sx, b, FILES[fi], False, None, [sx.heading])
            t['columns'] = cl
            t['flags'].append('columns-from-signature')
            t['_sec'] = sx
            t['_has_cols'] = True
            t['_cand'] = False
            raw_tables.append(t)
    # decide which raw entries are real tables
    tables = OrderedDict()
    dups = defaultdict(list)
    notes_only = []
    for t in raw_tables:
        s = t['_sec']
        if not t['columns'] or t['name'] in NON_TABLES:
            if t['name'] in NON_TABLES:
                t['columns'] = []
            notes_only.append(t)
            continue
        dups[t['name']].append(t)
    # choose primary
    chosen = {}
    for name, lst in dups.items():
        owner_files = [x for x in lst if not x['ref_only']]
        pool = owner_files or lst
        pool = sorted(pool, key=lambda x: -len(x['columns']))
        chosen[name] = pool[0]
        if len(lst) > 1:
            warnings.append('definition of `%s` in %s (kept %s:%d)' % (
                name, ', '.join('%s:%d%s' % (x['source']['file'][:2], x['source']['line'], ' [ref-only]' if x['ref_only'] else '') for x in lst),
                pool[0]['source']['file'][:2], pool[0]['source']['line']))
    for name, t in chosen.items():
        others = [x for x in dups[name] if x is not t]
        t['also_defined_in'] = [{'file': x['source']['file'], 'line': x['source']['line'], 'ref_only': x['ref_only']} for x in others]
        tables[name] = t

    # analyse text for chosen tables (attach sub-section text from children without candidate tables)
    # collect child sections text (sections whose candidates are not tables) into parent tables' text
    sec_tables = defaultdict(list)
    for name, t in tables.items():
        sec_tables[id(t['_sec'])].append(t)
    child_notes = defaultdict(list)
    for fi, s in all_secs:
        if s.level < 4 and not (s.parent is not None and s.level > s.parent.level and False):
            pass
    # children: sections deeper than a table section, until next section with level<=table section level
    ordered = [s for fi, s in all_secs]
    pos = {id(s): i for i, s in enumerate(ordered)}
    for name, t in tables.items():
        s = t['_sec']
        i = pos[id(s)] + 1
        extra, jsonb_docs = [], []
        while i < len(ordered) and ordered[i].level > s.level:
            ch = ordered[i]
            is_other_table = any(name2 in tables and tables[name2]['_sec'] is ch for name2 in ch.blocks)
            if not is_other_table:
                for ln, tx in ch.body:
                    extra.append((ln, tx))
                jsonb_docs.append(ch)
            i += 1
        for ln, tx in fix_patches.get(name, []):
            extra.append((ln, tx))
        t['_extra'] = extra
        t['_children'] = jsonb_docs
    for name, t in tables.items():
        b = t['_b']
        if t['_extra']:
            b.text = b.text + t['_extra']
        ct = t['_text'] + '\n' + '\n'.join(x for _, x in t['_extra'])
        t['_text'] = ct
        t['_full'] = ct + '\n' + '\n'.join(x for tt in b.sql for x in tt['constraints'])
        tenant_names = set()
        finalize_table(t, tenant_names)
        # jsonb docs from children / fences
        for ch in t['_children']:
            hm = re.search(r'JSONB?|schema|`v\s*[:=]', ch.heading, re.I)
            colhit = None
            for jc in t['jsonb']:
                if re.search(r'`(?:[a-z_]+\.)?' + re.escape(jc['column']) + r'`', ch.heading):
                    colhit = jc
            if colhit is None and hm:
                cs = heading_candidates(ch.heading)
                for jc in t['jsonb']:
                    if jc['column'] in cs:
                        colhit = jc
            if colhit is not None or hm:
                fence = next((f for f in ch.fences if f[0] in ('json', 'jsonc', '')), None)
                excerpt = '\n'.join(x for _, x in ch.body[:80] if not x.strip().startswith('```'))[:900]
                doc = {'heading': ch.heading, 'line': ch.line, 'anchor': ch.anchor, 'text': re.sub(r'\n{2,}', '\n', excerpt).strip()[:700]}
                if fence:
                    doc['example'] = fence[2][:1400]
                if colhit is not None:
                    colhit.setdefault('docs', []).append(doc)
                else:
                    t['jsonb'].append({'column': (heading_candidates(ch.heading) or ['(see heading)'])[0], 'notes': '', 'docs': [doc], 'note_only': True})
        # inline JSONB sentences
        for jm in re.finditer(r'JSONB\s+`([a-z_]+)`[^.\n]*', ct):
            for jc in t['jsonb']:
                if jc['column'] == jm.group(1) and not jc.get('docs'):
                    jc.setdefault('inline', jm.group(0)[:400])
        # drop columns' private keys, mark JSONB version key
        for jc in t['jsonb']:
            blob = (jc.get('notes') or '') + ' ' + ' '.join(d.get('heading', '') for d in jc.get('docs', [])) + ' ' + jc.get('inline', '')
            vm = re.search(r'`?(v|schema_version|format_version)`?\s*[:=]\s*`?(\d+)', blob) or re.search(r'\((?:schema (?:key )?)?`?(v|schema_version)`?:\s*(\d+)', blob)
            if vm:
                jc['version_key'] = vm.group(1)
                jc['version'] = int(vm.group(2))
        del t['_extra']
        del t['_children']

    # ---- stubs for tables mentioned only in headings with no columns (notes only) merged as mentions
    nocol = []
    for t in notes_only:
        nm = t['name']
        if nm in tables:
            continue
        if not t['_cand']:
            continue
        s = t['_sec']
        # sub-section (level >=4) whose parent has columns: treat as note of parent, not a table
        if s.level >= 4 or re.search(r'(?i)\bJSONB?\b|schema|payload|\bconfig\b|columns? of|example', s.heading):
            continue
        nocol.append(t)

    # ---- patches: ALTER TABLE ... ADD COLUMN and "table.col type" with gain keyword
    patch_log = []
    all_text_lines = []
    for fi, (num, dkey, fname, dname) in enumerate(FILES):
        lines = file_lines[fname]
        text = '\n'.join(lines)
        _p = os.path.join(HERE, 'ddl', os.path.splitext(fname)[0] + '.sql')
        if os.path.exists(_p):
            text += '\n' + open(_p, encoding='utf-8').read()
        for m in re.finditer(r'(?is)ALTER\s+TABLE\s+([a-z_][\w\.]*)\s+((?:ADD\s+COLUMN[^;]*?)(?:;|$))', text):
            tn = m.group(1)
            if tn not in tables:
                continue
            lno = text.count('\n', 0, m.start()) + 1
            for part in re.split(r',\s*\n\s*(?=ADD\s+COLUMN)|,\s*(?=ADD\s+COLUMN)', m.group(2)):
                pm = re.match(r'(?is)\s*ADD\s+COLUMN\s+(?:IF NOT EXISTS\s+)?([a-z_][a-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?(?:\[\])?)(.*)', part)
                if not pm:
                    continue
                cn, ty, rest = pm.groups()
                comment = re.search(r'--\s*(.*)$', rest.split('\n')[0])
                rest0 = re.sub(r'--.*', '', rest.split('\n')[0]).strip().rstrip(',;')
                if cn in {c['name'] for c in tables[tn]['columns']}:
                    continue
                nl = False if re.search(r'not null', rest0, re.I) else True
                dm = re.search(r'default\s+(.+?)(?:\s+(?:check|not null|null|references)\b|$)', rest0, re.I)
                c = mk_col(cn, ty, nl, dm.group(1).strip() if dm else None, comment.group(1).strip() if comment else '', False, 'patch')
                c['patch'] = {'file': fname, 'line': lno}
                tables[tn]['columns'].append(c)
                patch_log.append('%s.%s (%s:%d, ALTER TABLE ADD COLUMN)' % (tn, cn, fname[:2], lno))
        for n, l in enumerate(lines, 1):
            if not re.search(r'(?i)\b(gains?|adds?|added|new columns?|additive)\b', l) or re.search(r'(?i)\b(dropped|drops?|removed|do(?:es)? not exist|no `)', l):
                continue
            for m in re.finditer(r'`([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)`\*{0,2}\s*[:(]?\s*`?(uuid|text|int|bigint|boolean|timestamptz|jsonb|date|smallint|numeric|citext|bytea)\b([^`;.]*)', l):
                tn, cn, ty, rest = m.groups()
                if tn in tables and cn not in {c['name'] for c in tables[tn]['columns']}:
                    nl = False if re.search(r'not null', rest, re.I) else True
                    dm = re.search(r'default\s+([^\s,;)]+)', rest, re.I)
                    c = mk_col(cn, ty, nl, dm.group(1) if dm else None, 'added by patch/request text', False, 'patch')
                    c['patch'] = {'file': fname, 'line': n}
                    tables[tn]['columns'].append(c)
                    patch_log.append('%s.%s (%s:%d, prose)' % (tn, cn, fname[:2], n))
            for m in re.finditer(r'`([a-z_][a-z0-9_]*)`\s+(?:gains|adds)\s+`([a-z_][a-z0-9_]*)\s+(uuid|text|int|bigint|boolean|timestamptz|jsonb|date|smallint|numeric)([^`]*)`', l):
                tn, cn, ty, rest = m.groups()
                if tn in tables and cn not in {c['name'] for c in tables[tn]['columns']}:
                    c = mk_col(cn, ty, False if 'not null' in rest.lower() else True, None, 'added by patch/request text', False, 'patch')
                    c['patch'] = {'file': fname, 'line': n}
                    tables[tn]['columns'].append(c)
                    patch_log.append('%s.%s (%s:%d, gains)' % (tn, cn, fname[:2], n))
        # "`table` gains columns:" bullet lists
    # ---- compute derived stuff & stubs
    # reference-only tables that have no owner definition keep their parsed columns
    names = set(tables)

    # referenced but undefined
    referenced = defaultdict(set)
    for t in tables.values():
        for f in t['fks']:
            if f['target'] and f['target'] not in names:
                referenced[f['target']].add(t['name'])
    alias = {}
    for tg in list(referenced):
        for cnd in (tg + 's', tg.rstrip('s'), tg.replace('-', '_')):
            if cnd in names:
                alias[tg] = cnd
    stubs = OrderedDict()

    # explicit ref-only entries from nocol (e.g. headings stating owned elsewhere)
    for t in nocol:
        if t['name'] in names:
            continue
        stubs[t['name']] = t

    # ---- ERD edges
    erd_edges = []
    for fname, ln, code in mermaid_all:
        if not code.lstrip().startswith('erDiagram'):
            continue
        for m in re.finditer(r'^\s*([a-z_][a-z0-9_]*)\s+([|}o]{1,2}(?:--|\.\.)[|{o]{1,2})\s+([a-z_][a-z0-9_]*)\s*(?::\s*"?([^"\n]*)"?)?', code, re.M):
            a, card, b2, lab = m.groups()
            erd_edges.append({'a': a, 'b': b2, 'card': card, 'label': (lab or '').strip(), 'file': fname, 'line': ln})

    # tenant root FK
    for t in tables.values():
        if t['name'] in INSTANCE_NO_WORKSPACE_ID:
            t['columns'] = [c for c in t['columns'] if c['name'] != 'workspace_id']
        colnames = {c['name'] for c in t['columns']}
        t['has_workspace_id'] = 'workspace_id' in colnames
        # strip implicit workspace FK if present
        t['fks'] = [f for f in t['fks'] if not (f['columns'] == ['workspace_id'] and f['target'] == 'workspaces')]
        t['fks'] = [f for f in t['fks'] if f['target'] in names or f['target'] in alias or (f.get('explicit') and f['target'] and len(f['target']) > 2 and f['target'] not in ('CASCADE', 'ON', 'self'))]

    # inferred FKs for *_id columns lacking info
    singular_map = {}
    for nm in names:
        for stem in (nm[:-1] if nm.endswith('s') else None, nm[:-2] if nm.endswith('es') else None, nm[:-3] + 'y' if nm.endswith('ies') else None):
            if stem:
                singular_map.setdefault(stem, nm)
    for t in tables.values():
        fkcols = {c for f in t['fks'] for c in f['columns']}
        polycols = {p['id_column'] for p in t['polymorphic']}
        for c in t['columns']:
            nm = c['name']
            if nm in ('id', 'workspace_id') or nm in fkcols or nm in polycols or not nm.endswith('_id'):
                continue
            if re.search(r'(?i)logical|no fk|polymorphic|external|opaque|not a fk', c['notes']):
                continue
            dk = (t['name'], nm)
            if dk in fix_decisions and fix_decisions[dk]['decision'] in ('no-fk', 'unconstrained'):
                t.setdefault('unconstrained', []).append({'column': nm, 'kind': fix_decisions[dk]['kind'], 'decision': fix_decisions[dk]['decision'], 'reason': fix_decisions[dk]['reason']})
                fix_used.add(dk)
                continue
            stem = nm[:-3]
            tg = singular_map.get(stem)
            if tg is None and stem.endswith(('_user', '_by', 'user')) and 'users' in names:
                tg = 'users'
            if tg is None and stem.startswith('parent') and t['name'] in names:
                tg = t['name']
            if tg is None:
                m2 = re.match(r'^(?:parent|source|target|from|to|merged_into|default|primary|owner|related|linked|blocker|blocked|previous|next|root|origin)_(.+)$', stem)
                if m2:
                    tg = singular_map.get(m2.group(1))
            if tg is None:
                continue
            f = {'columns': [nm], 'target': tg, 'ref_columns': None, 'on_delete': None, 'inferred': True,
                 'composite': False, 'tenant': False, 'kind': 'fk'}
            t['fks'].append(f)
    for t in tables.values():
        for pp in t['polymorphic']:
            for key in ((t['name'], pp['id_column']), (t['name'], pp['type_column'])):
                if key in fix_decisions:
                    pp['intentional'] = True
                    pp['reason'] = fix_decisions[key]['reason']
                    fix_used.add(key)
                    break
    for t in tables.values():
        if (t['name'], 'retention') in fix_decisions:
            t['retention_default'] = fix_decisions[(t['name'], 'retention')]['reason']
            fix_used.add((t['name'], 'retention'))
        if (t['name'], 'created_at') in fix_decisions:
            t['created_at_exempt'] = fix_decisions[(t['name'], 'created_at')]['reason']
            fix_used.add((t['name'], 'created_at'))
    # resolve targets, mark column refs
    dangling = []
    for t in tables.values():
        colmap = {c['name']: c for c in t['columns']}
        newfks = []
        for f in t['fks']:
            tg = f['target']
            if tg not in names and f.get('explicit') and (
                    tg in SQL_TYPE_WORDS or (colmap and f['columns'] and not all(c in colmap for c in f['columns']))):
                # prose like `multiselect->text`, `fn(workspace_id) -> jsonb`, `lower(email) -> contact`: not an FK
                continue
            if tg not in names:
                if tg in alias:
                    f['target'] = tg = alias[tg]
                else:
                    if f.get('explicit') and tg and len(tg) > 2 and tg not in ('x', 'CASCADE', 'ON', 'self') and re.match(r'^[a-z][a-z0-9_]*$', tg):
                        dangling.append((t['name'], f['columns'], tg))
                    f['dangling'] = True
            if f.get('dangling'):
                continue
            tt = tables[tg]
            if f.get('by_convention'):
                if tt['has_workspace_id'] and 'workspace_id' in colmap and f['columns'][0] != 'workspace_id' and len(f['columns']) == 1:
                    f['columns'] = ['workspace_id'] + f['columns']
                    f['composite'] = True
                    if not f.get('ref_columns') or f['ref_columns'] == ['id']:
                        f['ref_columns'] = ['workspace_id', 'id']
                    f['kind'] = 'tenant'
                elif not tt['has_workspace_id']:
                    f['ref_columns'] = f.get('ref_columns') or ['id']
            # ref columns
            rc = f.get('ref_columns')
            tcols = {c['name'] for c in tt['columns']}
            if rc and any(x not in tcols for x in rc) and tcols:
                rc = None
                f['ref_columns'] = None
            if not rc:
                if f['composite'] and f['columns'][0] == 'workspace_id':
                    rc = ['workspace_id'] + (['id'] if len(f['columns']) == 2 else [])
                    if len(f['columns']) > 2:
                        rc = None
                else:
                    rc = ['id'] if 'id' in {c['name'] for c in tt['columns']} else (tt['pk'][:len(f['columns'])] or None)
                f['ref_columns'] = rc
            if f['composite'] and f['columns'][0] != 'workspace_id' and f['columns'][0] in colmap and 'workspace_id' in colmap and rc and rc[0] == 'workspace_id':
                pass
            f['kind'] = 'tenant' if (f['composite'] and f['columns'][0] == 'workspace_id' and rc and rc[0] == 'workspace_id') else ('composite' if f['composite'] else 'fk')
            f['tenant'] = f['kind'] == 'tenant'
            # nullable?
            f['nullable'] = all((colmap.get(cn) or {}).get('nullable') is True for cn in f['columns'] if cn != 'workspace_id') if any(cn != 'workspace_id' for cn in f['columns']) else False
            newfks.append(f)
        t['fks'] = newfks
        for f in t['fks']:
            non_ws = [cn for cn in f['columns'] if cn != 'workspace_id'] or f['columns']
            rcs = [x for x in (f['ref_columns'] or []) if x != 'workspace_id'] or (f['ref_columns'] or [])
            for k, cn in enumerate(non_ws):
                c = colmap.get(cn)
                if c is not None:
                    c['is_fk'] = True
                    c['ref_table'] = f['target']
                    c['ref_column'] = rcs[k] if k < len(rcs) else (rcs[0] if rcs else None)
                    if f.get('inferred'):
                        c['fk_inferred'] = True
        # polymorphic targets
        for p in t['polymorphic']:
            tg = []
            for v in p['values']:
                for cnd in plural_candidates(v):
                    if cnd in names and cnd != t['name'] or (cnd in names and cnd == t['name'] and v != t['name']):
                        tg.append(cnd)
                        break
            for m in RE_SPAN.findall(p['note']):
                if m in names and m not in tg:
                    tg.append(m)
            p['targets'] = list(OrderedDict.fromkeys(tg))
        for c in t['columns']:
            for k in ('_tail', '_sqlref'):
                c.pop(k, None)
        # unique / pk flags per fk (cardinality)
        pkset = set(t['pk'])
        uniqsets = [set(u['columns']) for u in t['unique'] if not u['predicate']] + ([pkset] if pkset else [])
        for f in t['fks']:
            fcs = set(f['columns']) - {'workspace_id'}
            f['one_to_one'] = any(fcs and fcs == (u - {'workspace_id'}) for u in uniqsets)

    # ---- owner domain
    own_map = {}
    for t in tables.values():
        own_map[t['name']] = t['domain']
    for t in tables.values():
        t['owner'] = t['domain']
        if t['ref_only'] and t['owner_hint'] in DOMAIN_BY_NUM:
            t['owner'] = DOMAIN_BY_NUM[t['owner_hint']][1]

    # ---- ERD relationship merge
    edges = []
    edge_keys = set()
    for t in tables.values():
        for f in t['fks']:
            key = ('fk', t['name'], tuple(f['columns']), f['target'])
            edges.append({'from': t['name'], 'to': f['target'], 'kind': f['kind'], 'columns': f['columns'],
                          'ref_columns': f['ref_columns'], 'on_delete': f.get('on_delete'),
                          'inferred': bool(f.get('inferred')), 'nullable': f.get('nullable'),
                          'one_to_one': f.get('one_to_one', False), 'source': 'table'})
            edge_keys.add((t['name'], f['target']))
    for t in tables.values():
        for p in t['polymorphic']:
            for tg in p['targets']:
                edges.append({'from': t['name'], 'to': tg, 'kind': 'polymorphic', 'columns': [p['type_column'], p['id_column']],
                              'ref_columns': ['id'], 'on_delete': None, 'inferred': True, 'nullable': True, 'one_to_one': False,
                              'source': 'polymorphic'})
    erd_only = []
    for e in erd_edges:
        a, b2 = e['a'], e['b']
        if a not in names or b2 not in names:
            continue
        card = e['card']
        # left side one/optional, right many => child is b2 (FK b2 -> a)
        left, right = card.split('--')[0] if '--' in card else card.split('..')[0], card.split('--')[1] if '--' in card else card.split('..')[1]
        child, parent = (b2, a)
        if left.startswith('}') or left.startswith('o') and left.endswith('{'):
            child, parent = a, b2
        if (child, parent) in edge_keys or (parent, child) in edge_keys:
            continue
        edge_keys.add((child, parent))
        edges.append({'from': child, 'to': parent, 'kind': 'fk', 'columns': [], 'ref_columns': None, 'on_delete': None,
                      'inferred': True, 'nullable': None, 'one_to_one': False, 'source': 'erd',
                      'label': e['label'], 'erd': '%s:%d' % (e['file'][:2], e['line'])})
        erd_only.append((child, parent, e['file'][:2]))
    for i, e in enumerate(edges):
        e['id'] = 'e%d' % i

    # ---- scope
    for t in tables.values():
        if t['name'] == 'workspaces':
            t['scope'] = 'tenant-root'
        elif 'system' in t['tags']:
            t['scope'] = 'system'
        elif 'instance-level' in t['tags'] or (not t['has_workspace_id'] and t['domain_num'] in ('03', '06', '01') and t['rls']['mode'] in ('instance-readonly', 'none') and 'global' not in t['tags']):
            t['scope'] = 'instance'
        elif t['has_workspace_id']:
            t['scope'] = 'tenant'
        else:
            t['scope'] = 'global'
    for t in tables.values():
        if t['scope'] == 'global' and t['name'] not in ('users', 'auth_identities', 'local_credentials'):
            parents = [f['target'] for f in t['fks'] if f['target'] in tables and tables[f['target']].get('has_workspace_id')]
            if parents or t['domain_num'] in ('04', '05'):
                t['scope'] = 'tenant'
                t['flags'].append('no-workspace-id-column-scope-inferred-from-parent')
        if t['name'] in ('users', 'auth_identities', 'local_credentials'):
            t['scope'] = 'global'
        t['source']['link'] = '../../data-model/%s#%s' % (t['source']['file'], t['source']['anchor'])

    # ---- cleanup private keys & build output
    out_tables = []
    for t in tables.values():
        for k in list(t):
            if k.startswith('_'):
                t.pop(k)
        out_tables.append(t)

    # stubs for referenced-but-undefined tables
    undefined = defaultdict(set)
    for (child, cols, tg) in dangling:
        undefined[tg].add(child)

    # ---- counts / validation
    total_cols = sum(len(t['columns']) for t in out_tables)
    nofk = [t['name'] for t in out_tables if not t['columns']]
    claims_per_file = defaultdict(list)
    for c in claims:
        claims_per_file[c['file']].append(c)
    per_domain = Counter(t['domain'] for t in out_tables)
    per_domain_heads = {d[1]: len(set(heading_names[d[0]])) for d in DOMAINS}
    nocol_names = sorted({t['name'] for t in nocol})
    generated = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    fk_count = sum(1 for e in edges if e['kind'] in ('fk', 'tenant', 'composite') and e['source'] == 'table' and not e['inferred'])
    meta = {
        'generated': generated,
        'tables': len(out_tables),
        'columns': total_cols,
        'edges': len(edges),
        'explicit_fks': fk_count,
        'tenant_fks': sum(1 for e in edges if e['kind'] == 'tenant'),
        'indexes': sum(len(t['indexes']) for t in out_tables),
        'domains': [{'num': d[0], 'key': d[1], 'file': d[2], 'name': d[3]} for d in DOMAINS],
    }
    schema = {'meta': meta, 'tables': out_tables, 'edges': edges}
    with open(os.path.join(HERE, 'schema.json'), 'w', encoding='utf-8') as f:
        json.dump(schema, f, indent=1, ensure_ascii=False)

    # ---------------- report
    R = []
    R.append('# Extract report\n')
    R.append('Generated %s by `db/extract.py` from `docs/data-model/0[1-6]-*.md`. Re-run `bash db/build.sh` after any data-model change.\n' % generated)
    R.append('## Counts\n')
    R.append('| Metric | Count |\n|---|---|')
    R.append('| Tables parsed | %d |' % len(out_tables))
    R.append('| Columns | %d |' % total_cols)
    R.append('| Edges total (FK + polymorphic + ERD-only + inferred) | %d |' % len(edges))
    R.append('| Explicit FKs from table text/columns | %d |' % fk_count)
    R.append('| of which composite tenant FKs `(workspace_id, x_id) -> x(workspace_id, id)` | %d |' % meta['tenant_fks'])
    R.append('| Inferred FKs (from `*_id` naming) | %d |' % sum(1 for e in edges if e['kind'] in ('fk',) and e['inferred'] and e['source'] == 'table'))
    R.append('| Polymorphic reference edges | %d |' % sum(1 for e in edges if e['kind'] == 'polymorphic'))
    R.append('| Relationships only found in the ERD blocks | %d |' % len(erd_only))
    R.append('| Indexes | %d |' % meta['indexes'])
    R.append('| Unique constraints | %d |' % sum(len(t['unique']) for t in out_tables))
    R.append('| CHECK constraints | %d |' % sum(len(t['checks']) for t in out_tables))
    R.append('| JSONB columns | %d |' % sum(len(t['jsonb']) for t in out_tables))
    R.append('| Tables with events | %d |' % sum(1 for t in out_tables if t['events']))
    R.append('| Tables with permission atoms | %d |' % sum(1 for t in out_tables if t['atoms']))
    R.append('| Patch columns added (ALTER TABLE / gains) | %d |' % len(patch_log))
    R.append('')
    R.append('## Per domain\n')
    R.append('| Domain | Tables parsed | Numbered headings with a table name | Columns | FKs | Indexes | Doc claim ("N tables") |')
    R.append('|---|---|---|---|---|---|---|')
    for d in DOMAINS:
        ts = [t for t in out_tables if t['domain'] == d[1]]
        cl = '; '.join('%d (line %d)' % (c['count'], c['line']) for c in claims_per_file.get(d[2], [])[:3]) or 'none'
        R.append('| %s %s | %d | %d | %d | %d | %d | %s |' % (d[0], d[1], len(ts), per_domain_heads[d[1]], sum(len(t['columns']) for t in ts), sum(len(t['fks']) for t in ts), sum(len(t['indexes']) for t in ts), cl))
    R.append('')
    R.append('Total numbered headings that name a table: %d (some headings define two tables, some are JSONB/sub-sections, some are reference-only).\n' % sum(per_domain_heads.values()))
    R.append('## Doc claims about table counts (first 140 lines of each file)\n')
    for c in claims:
        R.append('- `%s:%d` claims **%d**: %s' % (c['file'], c['line'], c['count'], c['text'][:150].replace('|', '/')))
    R.append('')
    R.append('### Claims outside the data-model folder\n')
    for c in ext_claims:
        R.append('- `docs/%s:%d` says **%d** tables (parsed total: %d): %s' % (c['file'], c['line'], c['count'], len(out_tables), c['text'].replace('|', '/')))
    if not ext_claims:
        R.append('- none found')
    R.append('')
    R.append('### Claim vs parsed (per domain)\n')
    for c in claims:
        dd = next(d for d in FILES if d[2] == c['file'])
        ts = {t['name'] for t in out_tables if t['domain'] == dd[1]}
        line_names = set()
        for sp in RE_SPAN.findall(c['text'] if len(c['text']) > 199 else c['text']):
            for x in re.split(r'\s*,\s*', sp):
                if RE_IDENT.match(x.strip()):
                    line_names.add(x.strip())
        full_line = file_lines[c['file']][c['line'] - 1]
        line_names = set()
        for sp in RE_SPAN.findall(full_line):
            for x in re.split(r'\s*,\s*', sp):
                if RE_IDENT.match(x.strip()):
                    line_names.add(x.strip())
        R.append('- %s claims %d, parsed %d (difference %+d).' % (dd[1], c['count'], len(ts), len(ts) - c['count']))
        if len(line_names) > 5:
            R.append('  - parsed but not named on the claim line: %s' % (', '.join('`%s`' % x for x in sorted(ts - line_names)) or 'none'))
            R.append('  - named on the claim line but not parsed in this domain: %s' % (', '.join('`%s`' % x for x in sorted(line_names - ts)) or 'none'))
    for d in DOMAINS:
        if d[2] not in claims_per_file:
            R.append('- %s makes no explicit table-count claim; parsed %d.' % (d[1], per_domain[d[1]]))
    R.append('')
    R.append('## Validation\n')
    R.append('- Dangling FK targets (FK parsed but target table not defined anywhere): **%d**' % len(dangling))
    for (a, cols, tg) in dangling[:60]:
        R.append('  - `%s(%s)` -> `%s`' % (a, ', '.join(cols), tg))
    R.append('- Tables with no columns parsed: **%d** table(s) emitted with 0 columns, plus %d heading candidates that are not tables (functions, roles, blueprint names) and were skipped' % (len(nofk), len(nocol_names)))
    for n in nofk:
        R.append('  - `%s` (kept, no columns)' % n)
    for t in nocol:
        R.append('  - `%s` heading at `%s:%d` (%s): no column definition found; not emitted as a table' % (t['name'], t['source']['file'], t['source']['heading_line'], t['source']['heading'][:70]))
    dup_all = [w for w in warnings if w.startswith('definition')]
    dup_true = [w for w in dup_all if len(re.findall(r'\d\d:\d+(?! \[ref-only\])(?=,|\s\(kept)', w.split('(kept')[0])) > 1]
    dup_n = len(dup_true)
    R.append('- Duplicate definitions (more than one non-reference-only definition): **%d**' % dup_n)
    for w in dup_true:
        R.append('  - ' + w)
    R.append('- Reference-only copies (marked `reference only` / `not defined here` in the heading, one canonical definition): **%d**' % (len(dup_all) - dup_n))
    for w in dup_all:
        if w not in dup_true:
            R.append('  - ' + w)
    R.append('- FK edges whose target exists but only as an ERD hint: %d (see `source: erd` in schema.json)' % len(erd_only))
    R.append('- Tables with FK columns but PK inferred as `id`: %d' % sum(1 for t in out_tables if t.get('pk_inferred')))
    R.append('- Tables without any PK: %d (%s)' % (sum(1 for t in out_tables if not t['pk']), ', '.join('`%s`' % t['name'] for t in out_tables if not t['pk'])[:600]))
    R.append('- Tables whose columns come only from prose (heuristic): %d' % sum(1 for t in out_tables if 'columns-from-prose' in t['flags']))
    R.append('- Columns with inferred type (bare names in prose): %d' % sum(1 for t in out_tables for c in t['columns'] if c.get('type_inferred')))
    inf_left = sum(1 for t in out_tables for f in t['fks'] if f.get('inferred'))
    poly_all = sum(len(t['polymorphic']) for t in out_tables)
    poly_ok = sum(1 for t in out_tables for p_ in t['polymorphic'] if p_.get('intentional'))
    uncon = sum(len(t.get('unconstrained', [])) for t in out_tables)
    R.append('- Inferred FKs (from `*_id` names) not yet verified or decided: **%d**; decided as unconstrained (documented reason): %d' % (inf_left, uncon))
    R.append('- Polymorphic reference pairs: %d, of which documented as intentionally unconstrained: **%d**' % (poly_all, poly_ok))
    colset = {(t['name'], c['name']) for t in out_tables for c in t['columns']}
    unused = [k for k in fix_decisions if k not in fix_used and not all(x.strip() in {c for (tn, c) in colset if tn == k[0]} for x in k[1].split(','))]
    R.append('- DB fix pass decision rows that matched nothing in the schema: %d%s' % (len(unused), (' (' + ', '.join('%s.%s' % k for k in unused[:12]) + ')') if unused else ''))
    try:
        base = json.load(open(os.path.join(HERE, 'baseline-before-fixpass.json')))
        R.append('')
        R.append('### Before / after the DB fix pass (baseline: %s)\n' % base['label'])
        R.append('| Metric | Before | After |')
        R.append('|---|---|---|')
        rows = [('Tables', base['tables'], len(out_tables)), ('Columns', base['columns'], total_cols), ('Edges (all kinds)', base['edges'], len(edges)),
                ('Explicit FKs', base['explicit_fks'], fk_count), ('Composite tenant FKs', base['tenant_fks'], meta['tenant_fks']),
                ('Indexes', base['indexes'], meta['indexes']), ('Dangling FK targets', base['dangling'], len(dangling)),
                ('Duplicate definitions (non ref-only)', base['duplicates'], dup_n), ('Tables without PK', base['no_pk'], sum(1 for t in out_tables if not t['pk'])),
                ('Tables parsed from prose only', base['prose_tables'], sum(1 for t in out_tables if 'columns-from-prose' in t['flags'])),
                ('Inferred FKs (unverified)', base['inferred_fks'], inf_left), ('Columns with guessed type', base['inferred_type_columns'], sum(1 for t in out_tables for c in t['columns'] if c.get('type_inferred'))),
                ('Unique constraints', base['unique_constraints'], sum(len(t['unique']) for t in out_tables))]
        for a_, b_, c_ in rows:
            R.append('| %s | %s | %s |' % (a_, b_, c_))
    except Exception as e_:
        R.append('- (baseline file missing: %s)' % e_)
    R.append('')
    R.append('### Tables parsed from prose only (check these against the source when precision matters)\n')
    R.append(', '.join('`%s`' % t['name'] for t in out_tables if 'columns-from-prose' in t['flags']) or 'none')
    R.append('')
    R.append('### Patch columns added\n')
    for p in patch_log:
        R.append('- ' + p)
    R.append('')
    R.append('### Reference-only tables (defined elsewhere)\n')
    for t in out_tables:
        if t['ref_only'] or t.get('also_defined_in'):
            R.append('- `%s` kept from `%s:%d`%s; other mentions: %s' % (t['name'], t['source']['file'][:2], t['source']['line'], ' (ref-only copy)' if t['ref_only'] else '', ', '.join('%s:%d%s' % (x['file'][:2], x['line'], ' ref-only' if x['ref_only'] else '') for x in t.get('also_defined_in', [])) or 'none'))
    R.append('')
    R.append('### Parse ambiguities and what was not parsed\n')
    R.append('- Constraint, index and FK extraction is regex based over prose; unusual phrasings can be missed. Counts above are lower bounds.')
    R.append('- Columns marked `type_inferred` (bare backticked names in prose lists) get a type guessed from the name suffix.')
    R.append('- Inferred FKs (`fk.inferred = true`, dashed in the explorer) come from `<x>_id` naming where `x` matches a table; verify before relying on them.')
    R.append('- Polymorphic references are detected from `<p>_type`/`<p>_id` column pairs without an FK; targets are guessed from enum values listed in notes.')
    R.append('- "Requests to other domains" tables are NOT applied as column patches (accept/reject status lives in other sections). Only `ALTER TABLE .. ADD COLUMN` blocks and "gains/adds `table.col type`" lines are applied.')
    R.append('- Dynamic/system objects (SQL functions, GUCs, roles, registries stored as seeds) are not tables and are not extracted.')
    R.append('- Orphan column tables with no table name in scope: %d' % sum(1 for fi, s in all_secs for ln, tx in s.pre if tx.startswith('[orphan')))
    for fi, s in all_secs:
        for ln, tx in s.pre:
            if tx.startswith('[orphan') or tx.startswith('[ambiguous'):
                R.append('  - %s:%d %s (%s)' % (FILES[fi][2][:2], ln, tx, s.heading[:60]))
    R.append('')
    R.append('### Tables mentioned in FKs/ERDs but not defined\n')
    R.append(', '.join('`%s`' % k for k in sorted(undefined)) or 'none')
    R.append('')
    with open(os.path.join(HERE, 'EXTRACT-REPORT.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(R) + '\n')
    print('tables=%d columns=%d edges=%d explicit_fk=%d tenant=%d indexes=%d dangling=%d nocols=%d dups=%d' % (
        len(out_tables), total_cols, len(edges), fk_count, meta['tenant_fks'], meta['indexes'], len(dangling), len(nofk) + len(nocol_names), dup_n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
