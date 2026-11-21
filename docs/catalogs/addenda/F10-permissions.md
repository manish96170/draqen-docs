# F10 permissions addendum (projects and roadmap)

Checked against `catalogs/permissions.md` 2.8 and addenda 01 to 06 on Nov 17. F10 uses only existing atoms: `project.read|create|edit|delete|archive|member.manage|update.post|dependency.manage|resource.manage|template.manage`, `project.label.manage`, `project.update.manage`, `milestone.manage`, `roadmap.read|share.manage|export`, `role_field.defaults.manage`, `member.role.assign`, `field.definition.manage`, `rule.manage.team` (setting gated), `rule.create`. One new atom:

| Atom | Description | Scopes | Conds | Member types | Plan | Audit | Guards (API / UI) |
|---|---|---|---|---|---|---|---|
| `project.subscriber.manage` | Add or remove other people as subscribers of a project (own subscription needs only `project.read`) | workspace,team,project | - | internal | `core` | log | POST/DELETE /v1/projects/{id}/subscribers (other users); Subscribers popover |

Default grants (catalogue role codes): OW A, AD A, DV ·, DL A, QA ·, PM A, SA ·, SL ·, VW ·, CA ·, CU ·, GU ·.

Implication: `project.subscriber.manage` implies `project.read`.

Semantics clarified (no new atom):

| Atom | Clarification |
|---|---|
| `project.edit` `own_only` | the actor is `projects.lead_id` or `created_by_id` (members are not owners). Gates every field of `PATCH /v1/projects/{id}` including custom field values (`custom`), team set, labels, status, health, priority, dates, roadmap drag. |
| `project.update.post` `own_only` | editing or deleting your own update; others' updates need `project.update.manage`. |
| `roadmap.read` for `guest` | only through a live share link; the guest principal sees `visibility='customer_visible'` projects only. |
| `rule.manage.team` on a project | resource team set = all teams of the project; effective when `rules.leads_can_manage` is true for the project's primary team (see F10 section 7, RULE-41). |
