# F10 events addendum (projects and roadmap)

Checked against `catalogs/events.md` and addenda 01 to 06 on Nov 17: the names below do not exist. Format and legend as in `events.md` 3.0 (columns Event | Trigger | Payload | Vis | WH | NT/RL | Other | Keys). Everything else F10 emits already exists: `project.*`, `project_update.*`, `milestone.created|updated|deleted`, `milestone.reached` (addendum 04), `project_label.*`, `project_template.*` (addendum 04), `project_role_default.updated` (addendum 03), `share_link.created|revoked|expired|accessed`, `favorite.*`.

| Event | Trigger · emitter | Payload extras · `updated_from` | Vis | WH | NT · RL | Other | Keys (`IK · OS · Store`) |
|---|---|---|---|---|---|---|---|
| `project.template_applied` | project created from a template (`POST /v1/projects` with `template_id`) · `planning` | `project_id, template_id, milestone_count int, issue_count int, document_count int, reminder_rule_id uuid?` | I | - | - | RT AN | V · P · `planning_events` [project] (IK `project.template_applied:{project_id}`) |
| `project.health_suggested` | nightly auto-suggest job stores a suggestion without changing health (setting `projects.auto_health_suggest` on, a manual update exists within 14 d) · `planning` | `project_id, suggested enum(on_track,at_risk,off_track), current?, expected_pct num, actual_pct num` | I | - | - | RT | N · P · OB (IK `project.health_suggested:{project_id}:{yyyymmdd}`) |
| `roadmap.exported` | `POST /v1/roadmap/exports` succeeded (csv rows produced or png ticket issued) · `planning` | `format enum(csv,png), row_count int, filter_hash str` (no filter body) | I | - | - | AU | N · W · AL (IK `roadmap.exported:{request_id}`) |

Payload enum extensions: none.

Consumer notes: `project.template_applied` is consumed by `analytics` only. `project.health_suggested` is a UI hint: it is read through `projects.suggested_health` inside `scope_snapshot` of the next update and the project header chip; it writes no notification.
