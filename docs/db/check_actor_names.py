#!/usr/bin/env python3
"""Fail if an old actor column name (D-DB-3 b, Nov 20 batch 14) is still used in the docs.
Scans docs/ (*.md, csv, yaml, json, py, js). Allowed: history files, the rename map itself,
event payload fields (catalogs/, event rows) and the API-name exceptions listed in ACTOR-COLUMN-RENAME.md."""
import os, re, sys, json
DOCS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = ('acknowledged_by accepted_by added_by ai_allowed_by answered_by applied_by approved_by changed_by code_access_enabled_by '
       'completed_by connected_by consent_by cosigned_by created_by decided_by disabled_by enabled_by granted_by '
       'include_internal_enabled_by include_restricted_enabled_by installed_by invited_by last_edited_by linked_by marked_by '
       'paused_by performed_by published_by redeemed_by removed_by requested_by resolved_by retired_by reviewed_by revoked_by '
       'rollback_requested_by suspended_by undone_by updated_by verified_by set_by started_by').split()
RX = re.compile(r'(?<![A-Za-z0-9_])(creator_id|(?:%s)(?:_user_id)?|[a-z_]+_by_user_id)(?![A-Za-z0-9_])' % '|'.join(OLD))
SKIP_DIRS = {'node_modules', '__pycache__', '.git', 'explorer', 'review', 'research'}
SKIP_FILES = ('spikes/PATCH-LOG.md', 'features/DECISIONS-ANSWERED.md', 'features/DECISIONS-FDOCS.md', 'REVIEW-PACK.md', 'review-findings.md',
              'PLAN-FOR-REVIEW.md', 'db/ACTOR-COLUMN-RENAME.md', 'db/DATA-MODEL-FIX-LIST.md', 'db/check_actor_names.py', 'features/INTEGRATION-REPORT.md', 'db/schema.json', 'db/baseline-before-fixpass.json')
SKIP_PREFIX = ('catalogs/',)
ALLOW = [('features/F14-customers.md', 'created_by: { type: object'), ('features/F05-issue-detail-collaboration.md', 'created_by: { $ref'),
         ('features/F00-platform-kit.md', 'traceparent, requested_by'), ('features/F04-issues-core.md', 'creator_id'),
         ('features/F21-import-sync-export.md', '`import_job.'), ('spikes/S7-sync-engine-prototype.md', 'creator_id'),
         ('db/audit.py', 'pat = {'), ('db/audit.py', "'updated_by':"), ('db/audit.py', "'deleted_by':")]
hits = []
for root, ds, fs in os.walk(DOCS):
    ds[:] = [d for d in ds if d not in SKIP_DIRS]
    for f in fs:
        if not f.endswith(('.md', '.csv', '.yaml', '.json', '.py', '.js')): continue
        p = os.path.relpath(os.path.join(root, f), DOCS)
        if p in SKIP_FILES or p.startswith(SKIP_PREFIX) or False: continue
        for i, l in enumerate(open(os.path.join(root, f), encoding='utf-8', errors='ignore'), 1):
            if 'D-DB-3' in l or '(was `' in l or any(p == a and s in l for a, s in ALLOW): continue
            for m in RX.finditer(l):
                hits.append((p, i, m.group(1), l.strip()[:140]))
for h in hits: print('%s:%d: %s | %s' % h)
print('old-name hits:', len(hits))
sys.exit(1 if hits else 0)
