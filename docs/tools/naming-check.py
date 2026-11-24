#!/usr/bin/env python3
"""Fail when a retired user-facing name appears in the docs (batch 28, "Names: Linear first").

Rule (glossary.md, "Names: Linear first"): the Linear name wins everywhere a user can see it; the Jira
name lives only in glossary.md and in the importer documentation (F21 Jira mapping).
Internal identifiers (tables, atoms, routes, events, API fields) are never checked: text inside
inline code spans and fenced code blocks is ignored.

Run: python3 tools/naming-check.py            (exit 1 with the list of hits)
     python3 tools/naming-check.py --list     (print the retired-name table)
"""
import os
import re
import sys

DOCS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

# (retired name regex, replacement name, group). Group "ui" is checked everywhere that is not allow-listed.
# Group "jira" (Jira vocabulary) is also allowed in the importer documentation.
RETIRED = [
    (r'Account and security', 'Security & access', 'ui'),
    (r'Roles and permissions', 'Permissions', 'ui'),
    (r'OAuth apps', 'Applications', 'ui'),
    (r'Plan and usage', 'Usage & limits', 'ui'),
    (r'Plan, usage and limits', 'Usage & limits', 'ui'),
    (r'Plan, usage and billing', 'Usage & limits, Billing', 'ui'),
    (r'Plan and billing', 'Billing', 'ui'),
    (r'Security policy', 'Workspace security', 'ui'),
    (r'(?<!Issue )(?<!issue )Security levels', 'Issue security levels', 'ui'),
    (r'Admin > Security\b', 'Admin > Workspace security', 'ui'),
    (r'Settings > Security\b', 'Settings > Workspace security', 'ui'),
    (r'Customers and organisations', 'Customer requests', 'ui'),
    (r'Labels, components, versions', 'Labels, components, releases', 'ui'),
    (r'Saved views', 'Views', 'ui'),
    (r'Workspace settings', 'Workspace', 'ui'),
    (r'General and terminology', 'Workspace', 'ui'),
    (r'Code and reviews', 'Code & reviews', 'ui'),
    (r'AI and agents', 'AI & agents', 'ui'),
    (r'Install app', 'Download apps', 'ui'),
    (r'Download desktop app', 'Download apps', 'ui'),
    (r'Asks \(intake\)', 'Asks', 'ui'),
    (r'Releases \(versions\)', 'Releases', 'ui'),
    (r'Members and roles', 'Members and permissions', 'ui'),
    (r'Project templates? \((configuration|Jira)', 'Blueprint', 'ui'),
    (r'\bSprints?\b', 'Cycle(s)', 'jira'),
    (r'\bWatchers?\b', 'Subscriber(s)', 'jira'),
    (r'\b(Fix|Affects) versions?\b', 'Fix release, Affects release', 'jira'),
]

# Files and folders where the retired names may appear (history, glossary, importer, research, generated copies).
ALLOW_PREFIX = (
    'review/', 'research/', 'spikes/', 'adr/', 'build/', 'db/', 'data-model/', 'browser-db/', 'diagrams/render',
    'catalogs/tools/', 'tools/pages-inventory/', 'tools/naming-check.py', 'tools/work-units/build.py',
)
ALLOW_FILES = {
    'glossary.md', 'PLAN-FOR-REVIEW.md', 'REVIEW-PACK.md', 'review-findings.md', 'SANITISE-REPORT.md',
    '01-benchmarks.md', '06-competitor-analysis.md', '07-linear-deep-dive.md', 'README-docs-index.md',
}
ALLOW_GLOB = (r'^features/DECISIONS-.*\.md$', r'^features/INTEGRATION-REPORT\.md$', r'^features/F29-mock-coverage\.md$')
# Importer documentation: the Jira group is allowed here.
IMPORTER = {'features/F21-import-sync-export.md', 'ui/admin-data.md', 'catalogs/addenda/01-events.md',
            'tools/work-units/work-units.csv', 'tools/work-units/work-units.json'}  # generated from F21 rows
SCAN_EXT = ('.md', '.csv', '.yaml', '.yml', '.json', '.txt')


def allowed(rel, group):
    if rel.startswith(ALLOW_PREFIX) or rel in ALLOW_FILES:
        return True
    if any(re.match(g, rel) for g in ALLOW_GLOB):
        return True
    if group == 'jira' and rel in IMPORTER:
        return True
    return False


def strip_code(line):
    return re.sub(r'`[^`]*`', lambda m: ' ' * len(m.group(0)), line)


def scan_file(rel, path):
    hits = []
    fence = False
    is_md = rel.endswith('.md')
    with open(path, encoding='utf-8', errors='replace') as fh:
        for n, line in enumerate(fh, 1):
            if is_md and line.lstrip().startswith('```'):
                fence = not fence
                continue
            if fence:
                continue
            text = strip_code(line) if is_md else line
            for pat, repl, group in RETIRED:
                if allowed(rel, group):
                    continue
                m = re.search(pat, text)
                if m:
                    hits.append((rel, n, m.group(0), repl, line.strip()[:110]))
    return hits


def main():
    if '--list' in sys.argv:
        for pat, repl, group in RETIRED:
            print(f'{pat}\t->\t{repl}\t[{group}]')
        return 0
    hits = []
    for root, dirs, files in os.walk(DOCS):
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '__pycache__')]
        for f in files:
            if not f.endswith(SCAN_EXT):
                continue
            path = os.path.join(root, f)
            rel = os.path.relpath(path, DOCS)
            hits.extend(scan_file(rel, path))
    for rel, n, found, repl, ctx in hits:
        print(f'{rel}:{n}: "{found}" -> use "{repl}" :: {ctx}')
    print(f'naming-check: {len(hits)} forbidden name(s) found' if hits else 'naming-check: clean')
    return 1 if hits else 0


if __name__ == '__main__':
    sys.exit(main())
