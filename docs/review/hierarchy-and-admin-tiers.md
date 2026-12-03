# Review: work hierarchy and admin tier simplification (proposal)

Date: Nov 24 2026. Status: analysis; **applied in batch 27 (Nov 24)** per the owner decisions in `features/DECISIONS-ANSWERED.md` (direction approved, initiatives counted GA and the two-workspace seat rule owner-approved; refinements are autopilot picks awaiting owner). Part A is formalised in `adr/015-work-hierarchy.md` (read it for the full rule table); this file gives the short version of A and the full analysis of B.

Method: read ADR-008, ADR-013, `multi-company-deployment.md`, `data-model/01-identity-access.md` (3.1, 3.2, 3.9, 3.11 to 3.19, 3.24 to 3.28), F02, F03 (references), F25 (units), F01 RULE-8 and RULE-35, F26 workspace switcher, `ui/admin-access.md`. Linear and Jira behaviour is **UNVERIFIED** unless a Draqen doc states it.

---

## Part A: hierarchy (summary)

**Verdict: yes, with changes.** Most of the proposal is already the design:

| Owner rule | Status in docs | Verdict |
|---|---|---|
| Epic is an issue type, no new table, one team | Already: `issue_types.level=2`, `epic -> issue/bug` rules (`02` 3.2, 3.3), enabled per team through `team_issue_types` | Keep |
| Issue has at most one epic and one project | Already: one `parent_id`, one `project_id` | Keep, say it in the glossary |
| Epics off per team by default | Mechanism exists (`team_issue_types`); only the Software seed enables epic | Seed change (0.2 unit) |
| Initiatives off per workspace | Not built (E5, P3) | One workspace setting when built |
| Depth cap | Already `issues.max_sub_issue_depth`, default 5, range 1..10 | No change |
| **Project derived from epic, not settable** | New | **Change to "copy once as default"**; enforced derivation costs about 3 units plus support burden |
| **Same-team parent and child** | Not written down (F04 RULE-6 has no team check) | **Add**, with "move carries children, clears parent" (1 unit) |
| Initiative | Not built | Single table, `projects.initiative_id`, no progress percentage; P3, 4 to 5 units. **Amended Dec 2 2026 (owner-approved Dec 2 2026): flat is superseded; multiple parents through `initiative_relations` (ADR-015 section 13), about +5 units (U-F10-47 to U-F10-51); amended Dec 3 2026 (owner-approved): a project may belong to several initiatives through `initiative_projects` (ADR-015 13.6), +6 counted units U-F10-52 to U-F10-57 and F21-U45** (simplified later the same day, owner-approved W1B7-O6: there is no `projects.initiative_id` column at all, no dual-write and no contract migration; initiative status, priority, labels and views join the first release, lead team and private initiatives follow it, W1B7-O7) |

**Units effect:** about **+2 units at launch** (same-team guard and move, seed, default-from-epic, two filter keys), about **+5 to 6 units in P3** (initiatives plus Linear initiative import). Owner version as written: +3 units more and an ongoing consistency burden.

**Where it adds complexity (honest):** five levels is one more than Linear; two ways to group an issue (epic and project) confuses users; derived project is the costliest rule; moves with children are bug-prone. All optional levels off by default is the mitigation. Details: ADR-015 sections 3, 4, 7.

---

## Part B: company, workspace and admin tiers

### B1. What exists today (counted)

Hierarchy in `multi-company-deployment.md` 1.1:

| Level | Concept | Mechanism |
|---|---|---|
| L0 | Instance superadmin | `instance_admins` `tier='superadmin'` (separate realm, MFA, barred from tenant data) |
| L1 | Deployment operator | `instance_admins` `tier='operator'` + `instance_operator_scopes` (F25-U50) |
| L2 | Company | = workspace (`workspaces` row + placement) |
| L3 | Company Owner and Admin | workspace roles |
| L4 | Employees | 7 built-in internal roles + custom |
| L5 | Customers and guests | member types `customer`, `guest` |

Plus (all from `01` and ADR-008):

- **Member types:** 3 (internal, customer, guest) as a hard ceiling.
- **Built-in roles:** 12, copied per workspace and editable.
- **Role scopes:** 6 (`workspace`, `team`, `project`, `issue_type`, `customer`, `label`); transition and field are dynamic atoms, not scopes.
- **Permission atoms:** about 366 in 20 catalogue groups (sum of the section headings of `catalogs/permissions.md`; plus dynamic `field.<key>.*` and `workflow.transition.*`).
- **Conditions:** 3 (`own_only`, `same_customer`, `status_category in`).
- **Visibility predicate layers:** L1 (team), L1b (security level), L1c (organisation), L2, L3 = 5.
- **Grant mechanisms beyond roles:** groups, elevations, access requests, issue shares, security levels (4 tables), support access grants, organisation grants.
- **Access tools:** view-as, explainer, access requests, elevations, access reviews (F02-17 to F02-19, F02-29).
- **Cross-company mode:** `organizations`, `workspace_organizations`, `organization_grants`, `organization_id` columns, layer L1c (F02-22, Enterprise only, off by default).
- **Tenancy tiers:** 3 (pooled, schema, silo), schema deferred to wave 2.
- **Teams:** hierarchical (`teams` with parent, `team_closure`, `team_members`), team-scoped assignments.

### B2. Complexity budget

| Concept | Owner's thinking | Current docs | Recommended minimal (launch) |
|---|---|---|---|
| Instance-level admin tiers | 1 (superadmin) | 2 (superadmin, operator + scopes) | **1** (superadmin; operator deferred, F25-U50) |
| Company layer above workspaces | 1 (superadmin sets up the company) | 0 (company = workspace) | **0** |
| Cross-workspace admin tier | 1 ("admin for workspaces") | 0 | **0** (an Admin in each workspace; see B4) |
| Workspace-level admin tiers | 1 | 2 (Owner, Admin) | **2** (Owner, Admin; keep, last-owner and billing split are cheap and valuable) |
| Team scope | 1 | 1 (team-scoped assignments) | **1** |
| Project scope | 1 | 1 (exists, `scope_type='project'`) | **1** (lead and member only, B5) |
| Other role scopes | 0 | 3 (`issue_type`, `customer`, `label`) | **1** (`customer` needed for service desk; `issue_type`, `label` deferred) |
| Total role scopes | 4 (ws, ws-group, team, project) | 6 | **4** (workspace, team, project, customer) |
| Built-in roles | not stated | 12 | **12** (templates cost nothing; they are seed data) |
| Member types | not stated | 3 | **3** |
| Predicate layers | not stated | 5 | **4** (L1c arrives only with cross-company mode, deferred) |
| Cross-company mode | no | built, Enterprise | **deferred until the first MSP customer** |
| Access tools | not stated | 5 | **3** (explainer, access requests + elevation, view-as; access reviews deferred) |
| Tenancy tiers | not stated | 3 | 2 at launch (pooled, silo; schema already wave 2) |
| Permission atoms | not stated | ~366 | unchanged (cutting atoms saves nothing; they are seed data) |
| Admin concepts the user must learn | 5 | about 9 | **5** (superadmin, owner, admin, team role, project role) |

Counting rule: only concepts a human operator or admin must understand or that need their own table, scope value, UI page or test suite count; seed rows (roles, atoms) are free.

### B3. Over-engineered or deferrable (ranked by saving)

| # | Item | Verdict | Saves (units, from F02 / F25 tables) | Risk of deferring |
|---|---|---|---|---|
| 1 | Cross-company mode (`organizations`, `organization_grants`, L1c, `organization_id` columns, F02-22 plus part of F02-26) | **Defer**; already Enterprise-gated and off, but it taxes every authz query and every table design review | 2 units + permanent L1c in the visibility predicate and tests | Low: only MSP customers; the multi-company deployment (ADR-013) already serves "many customers, no sharing" |
| 2 | Operator tier and scopes (F25-U50, `instance_operator_scopes`, `tier` column logic) | **Defer**; ship superadmin only, add `tier` default `superadmin` as an expand migration | 1 unit | Low until a hosted operator organisation with delegated staff exists |
| 3 | Access reviews (F02-19, `access_reviews`, items, sign-off, CSV) | **Defer** (compliance feature) | 1 unit + UI part of F02-29 | Low for launch; needed for SOC 2 style asks |
| 4 | Role scopes `issue_type` and `label` | **Defer** the scope values (the `scope_ok` CHECK and `applicable_scopes` are expand-only to widen) | about 1 unit across matrix editor (F02-28) and sweeps | Low; field and transition atoms already give per-field and per-transition control |
| 5 | `schema` tier | already wave 2 | 0 now | none |
| 6 | Schema-level groups of permission UI (compare mode, matrix import/export) | **Keep**; owner-decided, already built in F02-12 | 0 | n/a |

Total deferral saving: about **5 units and 2 predicate concepts**, with no loss of the launch feature set. These are recommendations for the owner; each is reversible by an expand-only migration. The docs mark some of these items as P or later already (tier column in the data-model files); the exact current tier of each unit is **UNVERIFIED** here and must be checked against `19-build-order.md` before deleting anything.

### B4. Question (1): add a Company layer above workspaces?

**Recommendation: no, not now.** Reasons from the docs:

1. ADR-013 already defines company = workspace as default and recommended. A Company layer would become a **fourth identity-and-data scope** (instance, company, workspace, team) and every authz, billing, audit and sync path would need a "which level" decision.
2. The use case "one company, two products with different teams" is normally **one workspace with two top-level teams** (teams are hierarchical, `team_closure`, team-scoped roles). That keeps cross-team projects, shared labels, one billing and one SSO. Two workspaces for one company are justified only when you need **separate admins, separate data isolation, separate plans, separate SSO or a regulatory boundary**.
3. Cross-workspace features do not exist and are costly: no cross-workspace issue sharing (`02` non-goals), `sync_id` is per workspace, RLS is per workspace, projects are within a workspace, notification inbox rows are tenant data.

**What a company admin gets without the layer:** the same person is Owner or Admin in workspace A and B (two memberships, same global `users` row). Cost: configure SSO twice (per-workspace `auth_realms`), two plans and two seat counts (a user in both workspaces counts as a seat in each, `F02-05` seat rule; confirm in billing), two audit logs.

**Minimal later form** if two-workspace companies become common (about 4 to 5 units):
- table `companies(id, name, billing_owner_user_id, plan reference)` and nullable `workspaces.company_id`;
- **purpose limited to billing and SSO templating**: one invoice and shared seat pool (F25), and "copy my realm to the other workspace" for SSO;
- **no new permission scope, no new role, no company-level data**: being "company admin" means being Owner in each workspace of the company, with an optional convenience list "my workspaces" that reuses the switcher (`identity.list_workspaces`, definer function);
- instance console groups workspaces by company for operators (metadata only).
Docs touched then: ADR-013 (new section), `01` 3.1 (column), F25 (billing owner, seat pool), F26 switcher grouping, `multi-company-deployment.md` 1.1 and 2.

### B5. Question (2): project-level permissions

**Recommendation: yes, but only through the existing engine, two roles, no separate permission scheme.**

Already in the docs: `role_assignments.scope_type='project'` (6 scope values, `01` 3.18), `project.manage`/`project.edit` atoms with scopes workspace, team, project (`04` 5.1), `project_members` explicitly **not** a permission source, `project_role_defaults` for issue role fields, `scoped overrides panel` (F02-28), `member.role.assign` evaluated at the target scope (F02 1648).

Minimal form:
1. Project roles are **two assignable templates**: *Project lead* (edit project, manage members and milestones, post updates) and *Project member* (add and edit issues of the project, post updates). They are ordinary rows in `roles` seeded per workspace (seed data, no new table).
2. They are granted at `scope_type='project'` by the project lead or an Admin, through `role_assignments` (existing escalation check applies).
3. They only **widen** access to the project object and its issues' project fields; they never override team-scoped issue permissions or security levels (the union rule, explicit `deny` wins, ADR-008).
4. Project lead field `projects.lead_id` stays and implicitly maps to the *Project lead* assignment (or: the lead is shown as a member with the assignment; pick one when implementing; simplest is that setting the lead creates the assignment).
5. No per-project permission matrix, no per-project custom roles in the UI at launch (admins can still use custom roles + scoped overrides through F02-28, which is the existing engine).

Cost: **about 1 unit** (seed two role templates, lead-to-assignment sync, project Members tab wiring) on top of the existing F10 members tab. Complexity added to concepts: **0 new concepts** (the scope exists).

### B6. Question (3): one user in several workspaces

What the docs say (verified):
- **Identity vs membership:** `users` are global; access is per workspace through `workspace_members` + roles (`01` decision 1). One user has several `auth_identities` (`01` 3.3). Unique `(workspace_id, user_id)`: one membership per workspace; a customer contact belongs to exactly one organisation (D-sd-1).
- **Sessions:** a token resolves to exactly one member of exactly one workspace; a Firebase or OIDC token valid for several workspaces needs the `X-Draqen-Workspace` hint; cross-workspace sessions are separate `user_sessions` rows (F01 RULE-8, RULE-35).
- **Switching:** `WorkspaceSwitcher` fed by `navigation.workspaces` (other workspaces of the user), hidden when length <= 1; "switching = change DB + re-bootstrap" (F26 874); RLS cannot list other workspaces, so the list comes from the definer function `identity.list_workspaces` (DEC-1). Embedded mode can pin the workspace.
- **Notifications:** inbox rows are tenant data (`notifications`, F17 RULE-30, per workspace); email preferences and quiet hours resolve per `(workspace, team, user)` (F17 policy line 1048). **No cross-workspace aggregate** (unread badge across workspaces, combined digest) is specified; I found no such rule (UNVERIFIED absence, grep only).

Recommendation (minimal, mostly already decided):
1. Keep identity global, membership per workspace, **one session per workspace**, no cross-workspace permissions.
2. The switcher lists workspaces by name only. An "unread in another workspace" dot is **not proposed at launch**: it needs a cross-tenant read and breaks the RLS rule. Offer instead a **per-user digest email that is per workspace** (default) and an optional later "all workspaces" digest built from the control-plane member index `control.tenant_member_index` (metadata only: counts, never content). Record as a P3 idea.
3. Preferences: user profile (name, avatar, language) is global (`users`); notification, theme-at-workspace and shortcut preferences stay per workspace unless already global in `ui/preferences.md` (check when implementing; UNVERIFIED).
4. A company with two workspaces gets no cross-notification, no cross-search, no cross-project; if that is needed it is an argument for one workspace with two teams.

### B7. Recommended minimal model

```
Instance        superadmin only (hosted: Draqen staff; self-hosted: the company IT person). Barred from tenant data; support access grant for help.
Workspace       = a company. Owner(s) + Admin(s). Billing, SSO realms, security policy, roles live here.
Team            hierarchical; team lead / member by role assignment at scope team.
Project         optional; Project lead / Project member by role assignment at scope project.
Customer        scope for service desk only (customer admin / user).
User            global identity; one membership per workspace; one session per workspace; switcher.
```
Admin concepts to learn: superadmin, owner, admin, team role, project role (5). "Admin for several workspaces" = Admin membership in each (no new concept). "Product A and product B in one company" = one workspace, two top-level teams (default advice); two workspaces only if separate admins, SSO, billing or isolation are required.

### B8. Migration path if more is needed later (all expand-only)

| Need | Step | Touches |
|---|---|---|
| Operator staff for a hosted fleet | add `instance_admins.tier` (default `superadmin`) + `instance_operator_scopes` | `01` 3.28, F25-U50 |
| Company grouping | `companies` + nullable `workspaces.company_id`; billing owner, seat pool, SSO copy | `01` 3.1, ADR-013, F25, F26 |
| MSP sharing between companies | enable cross-company mode (tables and L1c already specified) | F02-22, `01` 3.11 |
| Compliance reviews | build F02-19 | F02 |
| More scopes | widen `scope_ok` CHECK and `applicable_scopes` | `01` 3.0, 3.15 |
| Cross-workspace notifications | digest via control-plane index, metadata only | F17, ADR-013 section 4 |

### B9. Docs and units that would change if the recommendations are accepted

| Doc | Change |
|---|---|
| `multi-company-deployment.md` 1.1 | note: operator tier deferred; add "one company, two products = one workspace with two teams" advice; document the two-workspace cost (SSO twice, seats twice) |
| `adr/013-multi-company-tenancy-tiers.md` | decision 6: operator deferred; add "company layer: not now, minimal later form" paragraph (Proposed ADR, edit is allowed by the owner) |
| `data-model/01-identity-access.md` 3.28 | `tier` column optional at launch |
| `features/F25-billing-plans-instance-admin.md` | F25-U50 moved to later |
| `features/F02-members-roles-access.md` | F02-19 (reviews) and F02-22 (organisations) tier later; scope list at launch; two project role templates in F02-13 seed |
| `ui/admin-access.md` 2 | add Project lead and Project member to the role list (14 roles) or note they are project-scope templates |
| `features/F10-projects-roadmap.md` | Members tab: assign Project lead/member through role assignments |
| `docs/19-build-order.md`, `docs/04-phases.md` | tier changes for the deferred units |

**Units effect of Part B:** about **-5 units** at launch (cross-company 2, operator 1, reviews 1, two scopes 1) and **+1 unit** (project roles), net about **-4 units**; plus a later optional +4 to 5 for the Company grouping if two-workspace customers appear.

### B10. Unverified claims

- Linear and Jira behaviour (cross-team sub-issues, multi-initiative projects, Jira Plans initiatives, Jira project roles) is from product knowledge.
- Whether seats are counted once or per workspace for a user in two workspaces: not checked in F25 for this review.
- Exact tier (launch, GA, later) of each F02 and F25 unit named above: not verified against `19-build-order.md`.
- Unit sizes are estimates; one unit is one row of a feature-doc work-unit table.
- Absence of cross-workspace notification aggregation is from searching F17, data-model 06, `ui/inbox.md` and `ui/preferences.md` only.
