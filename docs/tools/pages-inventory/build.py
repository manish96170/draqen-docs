#!/usr/bin/env python3
"""Regenerate docs/13-ui-pages-inventory.md from the mock route list.

Source of truth for routes: draqen-mock-ui/src/pages/inventory.js (read through node) plus the
page folders and aliases.js of the mock. Spec status comes from each ui/*.md (H1 suffix).
Pages that the docs mention but the mock has no route for are listed in EXTRA below.
Run: python3 tools/pages-inventory/build.py
"""
import json, os, re, subprocess, sys

DOCS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MOCK = os.path.abspath(os.path.join(DOCS, '..', 'draqen-mock-ui'))
OUT = os.path.join(DOCS, '13-ui-pages-inventory.md')

JS = ("import {INVENTORY} from '%s/src/pages/inventory.js';"
      "console.log(JSON.stringify(INVENTORY.map(r=>({id:r.id,path:r.path,title:r.title,area:r.area,doc:r.doc,kind:r.kind||'',open:!!r.open}))));") % MOCK


def mock_rows():
    out = subprocess.run(['node', '--input-type=module', '-e', JS], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def aliases():
    t = open(os.path.join(MOCK, 'src/pages/aliases.js')).read()
    return dict(re.findall(r"'?([\w-]+)'?:\s*'([^']+)'", t))


def spec_status(doc):
    if not doc.startswith('ui/'):
        return None
    t = open(os.path.join(DOCS, doc)).readline()
    m = re.search(r'\(([^)]*)\)\s*$', t)
    return m.group(1) if m else 'unknown'


# Pages named in the docs that have no mock route: (area, page, route or '-', where it is mentioned, spec)
EXTRA = [
    ('Admin', 'Notifications (admin)', '-', 'ui/admin.md section 4; needed by ui/inbox.md', 'no spec', 'T'),
    ('Platform', 'Status screens: 404, maintenance, account banned', '-', 'ui/shell.md (403 only), F26 9.4 NotFound, F25 ban screen', 'no ui spec', 'T'),
    ('Platform', 'Standalone login', '-', 'ui/shell.md modes table', 'no spec', 'T'),
    ('Customer shell', 'Customer profile', '-', 'ui/shell.md (customer layout)', 'no spec', 'T'),
    ('Insights', 'TV wall display (token URL and kiosk session)', '/tv/<token>', 'ui/dashboards.md', 'section in ui/dashboards.md, no mock', 'P (N20)'),
    ('Insights', 'TV wall display (dashboards route)', '/dashboards/tv', 'ui/dashboards.md', 'section in ui/dashboards.md, no mock', 'P (N20)'),
    ('Insights', 'Dashboard share link (guest principal)', '/s/<token>', 'ui/dashboards.md', 'section in ui/dashboards.md, no mock', 'P (N20)'),
    ('Work', 'Provider link resolver (interstitial)', '/r/{provider}/{path}', 'ui/reviews.md', 'section in ui/reviews.md, no mock', 'P (default, owner may change)'),
    ('Content', 'Public knowledge-base site (server-delivered)', 'separate origin', 'ui/knowledge-docs.md', 'section in ui/knowledge-docs.md; mock `kb-site` previews it', 'P (N20)'),
    ('Personal', 'Preferences > Sync diagnostics', '-', 'features/F26 9.x status chip and sync popover', 'no ui spec', 'L'),
    ('Admin', 'Strict data rules', '-', 'ui/admin-workspace.md 6a; follows F26-U48 to U51', 'section in spec, no mock', 'L (default, owner may change)'),
    ('Admin', 'Local data on devices', '-', 'ui/admin-data.md 3a', 'section in spec, no mock', 'L (default, owner may change)'),
    ('Admin', 'Project code-review settings', '/projects/:id/settings/reviews', 'ui/reviews.md section 8', 'section in spec, no mock', 'P (default, owner may change)'),
    ('Admin', 'Data > Archive (F30)', '-', 'features/F30 section 9; F30 is after the first release (draft)', 'no ui spec', 'P (F30 after first release)'),
    ('Admin', 'Realtime settings (workspace tab; the team tab is built)', 'tab', 'ui/admin-workspace.md, ui/admin-teams.md', 'section in spec, no mock for the workspace tab', 'P (N2)'),
    ('Settings', 'Workspace menu, help menu, user menu (shell pieces, no route; built in the mock)', '-', 'ui/shell.md 2.3; F26-U53, F26-U54', 'section in spec; mock built', 'L (default, owner may change)'),
    ('Settings', 'Issue templates manager (workspace and team)', '/settings/planned/issue-templates', 'ui/admin-teams.md 1a', 'section in spec, placeholder in mock', 'P (default, owner may change)'),
    ('Settings', 'Project labels, project templates, project statuses, project updates default (four placeholders, same path pattern)', '/settings/planned/project-labels', 'ui/planning.md 4a, ui/admin-workspace.md 1a', 'section in spec, placeholders in mock', 'P (default, owner may change)'),
    ('Settings', 'Document templates manager', '/settings/planned/documents', 'ui/knowledge-docs.md', 'line in spec, placeholder in mock', 'P (default, owner may change)'),
    ('Settings', 'Releases settings, Asks (two placeholders)', '/settings/planned/releases', 'ui/planning.md 4, ui/admin-integrations.md 6a', 'section in spec, placeholders in mock', 'P (default, owner may change)'),
    ('Settings', 'AI & agents (`/admin/ai`)', '/settings/planned/ai-agents', 'features/F18 9.6 (units F18-30 to F18-32)', 'section in feature doc, placeholder in mock', 'after first release (proposal)'),
    ('Settings', 'Loops (tab next to Rules)', '/settings/planned/loops', 'features/F18 9.6 (units F18-33 to F18-36)', 'section in feature doc, placeholder in mock', 'after first release (proposal)'),
    ('Settings', 'MCP connectors (outbound)', '/settings/planned/mcp-connectors', 'features/F28 9.5 (F28-U48 to U50)', 'section in feature doc, placeholder in mock', 'after first release (proposal)'),
    ('Settings', 'Google Sheets, Custom emojis, Pulse, Agent personalization (four placeholders)', '/settings/planned/google-sheets', 'F21-U41 to U43, F05-U33 to U35, F17 scope note, F26-U55', 'units in feature docs, placeholders in mock', 'after first release (proposal)'),
]

# Tier (ui/README-ui-set.md section 1b): L = first-release slice, P = after first release,
# T = decide when its unit is scheduled. A trailing '*' marks a default the owner has not confirmed.
TIER_BY_DOC = {
    'ui/shell.md': 'L', 'ui/inbox.md': 'L', 'ui/issue-list.md': 'L', 'ui/issue-detail.md': 'L',
    'ui/issue-create.md': 'L', 'ui/views-search-home.md': 'L', 'ui/preferences.md': 'L',
    'ui/responsive-pwa.md': 'L',
    'ui/planning.md': 'L*', 'ui/customers-support.md': 'P*', 'ui/knowledge-docs.md': 'P*',
    'ui/dashboards.md': 'P*', 'ui/reviews.md': 'P*', 'ui/admin-workspace.md': 'L*',
    'ui/admin-teams.md': 'L*', 'ui/admin-access.md': 'L*', 'ui/admin-fields.md': 'L*',
    'ui/admin-workflow.md': 'L*', 'ui/admin-automation.md': 'P*', 'ui/admin-integrations.md': 'P*',
    'ui/admin-data.md': 'P*', 'ui/admin-sla.md': 'P*', 'ui/admin.md': 'P*',
}
TIER_BY_ROUTE = {
    '/roadmap': 'P*', '/releases': 'P*',
    '/admin/blueprints': 'P*', '/admin/branding': 'P*',
    '/admin/auth': 'P*', '/admin/customers': 'P*', '/admin/access-tools': 'P*',
    '/portal/tickets': 'P (N20)', '/portal/new': 'P (N20)', '/portal/ticket/:id': 'P (N20)',
    '/portal/kb': 'P (N20)', '/kb/site': 'P (N20)',
    '/admin/import': 'L*',
    '/admin/reviews': 'P*', '/preferences/code-reviews': 'P*',
}


def tier_of(doc, route):
    if route in TIER_BY_ROUTE:
        t = TIER_BY_ROUTE[route]
    elif doc in TIER_BY_DOC:
        t = TIER_BY_DOC[doc]
    else:
        t = 'T'
    return t.replace('*', ' (default, owner may change)')


# Display names, Linear first (docs/glossary.md "Names: Linear first", batch 28). The mock inventory
# still carries some Jira-derived titles (see review/ui-design/MOCK-TODO.md); the docs use these.
TITLE_BY_ROUTE = {
    '/admin/roles': 'Permissions',
    '/admin/security': 'Workspace security',
    '/admin/security-levels': 'Issue security levels',
    '/admin/oauth-apps': 'Applications',
    '/admin/billing': 'Billing',
    '/plan': 'Usage & limits',
    '/preferences/account': 'Security & access (with Profile)',
    '/preferences/code-reviews': 'Code & reviews',
    '/admin/labels': 'Labels, components, releases',
    '/admin/customers': 'Customer requests (settings)',
    '/customers/requests': 'Customer requests',
    '/admin/sla': 'SLAs',
    '/views': 'Views',
    '/admin/import': 'Import & export (Import)',
    '/admin/export': 'Import & export (Export)',
    '/admin/general': 'Workspace',
    '/admin/workspace': 'Workspace (alias)',
}

BATCH27 = '''## Added in batch 27 (Nov 24 2026; names aligned in batch 28)
| Area | Page | Route | Spec | Tier |
|---|---|---|---|---|
| Planning | Initiatives list and detail (flag `planning.initiatives_enabled`) | `/initiatives`, `/initiatives/:slug` | `ui/planning.md` 4a.1 | GA |
| Settings > Projects | Statuses, Labels, Updates, Templates | `/admin/project-statuses`, `/admin/project-labels`, `/admin/project-updates`, `/admin/project-templates` | `ui/admin-workspace.md` 3c to 3f | GA |
| Settings > Issues | Templates manager | `/admin/templates` | `ui/admin-workspace.md` 3b | GA |
| Admin | Notifications | `/admin/notifications` | `ui/admin-notifications.md` | GA |
| Admin | Billing, Usage & limits | `/admin/billing`, `/admin/workspace/plan` | `ui/admin-billing.md` | T |
| Features | Pulse (after first release, proposal) | `/pulse` | F17-U47 | later |
'''

MOCK_ONLY = ('hub', 'diagrams', 'diagram-view', 'design-map')


def main():
    rows = mock_rows()
    al = aliases()
    built = {d for d in os.listdir(os.path.join(MOCK, 'src/pages')) if os.path.exists(os.path.join(MOCK, 'src/pages', d, 'page.jsx'))}
    L = []
    L.append('# UI pages inventory')
    L.append('')
    L.append('Generated by `tools/pages-inventory/build.py` from the mock route list (`draqen-mock-ui/src/pages/inventory.js`, aliases and page folders). Do not edit the tables by hand: change the mock inventory or the `EXTRA` list in the script and rerun.')
    L.append('')
    L.append('Each page spec in `ui/` covers the five items of `ui/README-ui-set.md` section 4: layout, states, actions, data access and shortcuts. Pages outside the first-release slice (tier P or T) need only layout and actions. The Tier column follows `ui/README-ui-set.md` section 1b: L = first-release slice, P = after first release, T = decide when its unit is scheduled; "default, owner may change" marks a value the owner has not confirmed.')
    L.append('')
    L.append('Spec status is the suffix of the spec title. Mock column: `built` = own page folder, `alias -> route` = redirects to a built page, `stub` = placeholder from the inventory. The route table of record is the mock.')
    L.append('')
    L.append('## Product pages (mock routes)')
    L.append('')
    L.append('| Area | Page | Route | Spec | Spec status | Mock | Tier |')
    L.append('|---|---|---|---|---|---|---|')
    nospec = []
    for r in rows:
        if r['id'] in MOCK_ONLY:
            continue
        doc = r['doc']
        st = spec_status(doc)
        if st is None:
            spec = f"`{doc}`"
            st = 'no ui spec'
            nospec.append(r['id'])
        else:
            spec = f"`{doc}`"
        if r['id'] in built:
            m = 'built'
        elif r['id'] in al:
            m = f"alias -> `{al[r['id']]}`"
        else:
            m = 'stub'
        route = r['path']
        title = TITLE_BY_ROUTE.get(route, r['title'])
        L.append(f"| {r['area']} | {title} | `{route}` | {spec} | {st} | {m} | {tier_of(doc, route)} |")
    L.append('')
    L.append('## Pages named in the docs without a mock route')
    L.append('')
    L.append('| Area | Page | Route | Mentioned in | Spec | Tier |')
    L.append('|---|---|---|---|---|---|')
    for a, p, rt, w, s, t in EXTRA:
        L.append(f'| {a} | {p} | {"`"+rt+"`" if rt not in ("-","tab") else rt} | {w} | {s} | {t} |')
    L.append('')
    L.append('## Mock-only pages (not product scope)')
    L.append('')
    L.append('`hub` (review hub), `diagrams`, `diagram-view`, `design-map`: design-review scaffolding of the mock (`/hub`, `/diagrams`, `/diagram/:id`, `/design-map`).')
    L.append('')
    L.append('## Specs without an own inventory page')
    L.append('')
    L.append('`ui/admin.md` (structure of the admin area), `ui/responsive-pwa.md` (platform behaviour), `ui/shell.md` (frame, covered by routes above).')
    L.append('')
    if nospec:
        L.append('## Mock pages whose spec is outside `ui/`')
        L.append('')
        L.append('Ids: ' + ', '.join(f'`{i}`' for i in nospec) + '.')
        L.append('')
    L.append(BATCH27)
    open(OUT, 'w').write('\n'.join(L))
    print('wrote', OUT, len(rows), 'mock rows,', len(nospec), 'without ui spec')


if __name__ == '__main__':
    sys.exit(main())
