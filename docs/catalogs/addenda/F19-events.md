# Addendum F19: events added by `features/F19-webhooks-api-keys-oauth.md`

Same table format and legend as `catalogs/events.md` section 3.0. Emitter module `webhooks` (W) or `identity` (I-mod). Visibility internal, no webhook unless stated. No new permission atoms are needed (see `F19-permissions.md`).

| Event | Trigger · emitter | Payload extras · `updated_from` | Vis | WH | NT · RL | Other | Keys |
|---|---|---|---|---|---|---|---|
| `api_key.updated` | rename or change of team restriction of a key (scopes and expiry are immutable: rotate instead) | `key_id uuid, changes [{key str, old, new}]` (keys `name`, `team_ids`) | I | — | — | AU | V · W · AL |
| `oauth_app.approval_requested` | an app created by a non-approver lands in `pending_approval` | `app_id uuid, requested_by uuid, scopes str[]` | I | — | NT: system_notice (holders of `oauth_app.approve`) | AU | V · W · AL |
| `oauth_grant.reuse_detected` | a rotated refresh token was presented again; the whole grant is revoked | `grant_id uuid, app_id uuid, user_id uuid, token_id uuid` | I | — | NT: system_notice (grantor, admins) | AU SIEM | `oauth_reuse:{grant_id}:{token_id}` · E · AL |
| `webhook.url_changed` | `url` or `custom_headers` edited on a hook (always audited, mandatory when `include_internal` or `include_restricted` is on) | `webhook_id uuid, old_host str, new_host str, internal bool, restricted bool` | I | — | — | AU | V · W · AL |
