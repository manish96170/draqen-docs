# UI: Personal preferences (draft v0.1)

Status: draft from Nov 16 answers. Related: `ui/shell.md`, `ui/inbox.md`, Linear preferences doc, ADR-009.

| Section | Contents |
|---|---|
| Appearance and regional | Theme (light/dark/system/host; no user custom theme in v1, N4 a; only light and dark palettes ship, `system` follows the OS, `host` the embedding app; user themes are a later extension, design-system 3.1), density, font size (three steps: small 0.875, medium 1, large 1.125, N3), pointer cursor, underlined links, language, timezone, date/time/number formats, first weekday |
| Notifications | Matrix type x channel (inbox, email, Slack, Teams, push), digest schedule, quiet hours, snooze defaults; items locked by admin shown as managed |
| Shortcuts | Searchable list from `shortcuts.json`, conflict detection, rebinding, reset, "disable single-key shortcuts" toggle for accessibility |
| Behaviour | Default home, auto-assign to self on create / on start, comment submit key (`Enter` vs `Mod+Enter`), emoji conversion, open links in same tab, default issue view layout, remember last used type/team |
| Security & access | Profile (name, avatar, role titles), personal API keys, connected accounts (Slack, Git providers), sessions/devices (revoke), 2FA status (managed by host/auth realm), sign-out everywhere (via host) |
| Translation | Auto-translate content off/on-demand/auto, target language, show original toggle |
| Accessibility | Reduce motion, high contrast, larger targets, screen-reader hints, focus ring style |
| Layout | Reset sidebar layout, manage favorites, reset hidden items |

**Settings shell (added Nov 23, batch 26; proposals awaiting owner).** The five Preferences pages and every settings page share one side nav (`ui/shell.md` 2.4), group **Personal**. Mapping of Linear's Personal group to these sections: Preferences = Appearance, Behaviour, Translation, Accessibility, Layout; **Profile** (first card) and **Security & access** (the rest of the same page, route `/preferences/account`: sessions and devices, 2FA status, personal API keys; passkeys deferred, F01 D-F01-9); Notifications = Notifications; **Code & reviews** = `ui/reviews.md` 9; **Connected accounts** = the connected-accounts section (Slack and Teams rows, Git providers; F20 `ConnectedAccountsSection`, F01 D-F01-11); **Agent personalization** is **after first release** (F26-U55): one section "AI" (personal agent instructions, a switch per AI feature the workspace enabled), hidden unless entitlement `ai` and a workspace AI feature are on, default off, no custom prompts sent without workspace consent (F18-31). The "Sessions and devices" section exists in the mock.

Stored in `user_prefs` (with workspace default inheritance X1); `GET/PATCH /v1/me/prefs`; applied instantly via tokens (no reload). Customers see a reduced version (appearance, language, notifications, translation, accessibility).

**Data access:** `ui/data-access.md`. This page differs: Synced: Prefs (including shortcut overrides), Setting (effective subset). On demand: notification prefs `GET/PATCH /v1/me/notification-prefs` via RTK Query. Mutations: `PATCH /v1/me/prefs` (queued, applied instantly through tokens).

**Connected accounts: Slack and Teams rows (batch 27; spec, proposal awaiting owner; unit F20-U38).** Settings > Account > Connected accounts lists personal links: Slack, Microsoft Teams, Git providers, Calendar (later). Each row: provider icon, linked identity (display name only), status chip (linked, expired, not linked), **Link** or **Unlink**. Slack and Teams rows are visible only when the workspace installed that integration (F20); **Link** starts the OAuth or bot-consent flow and returns to this page, attributing messages, unfurls and create-from-message actions to the user. **Unlink** keeps past attribution, stops notifications to that identity and confirms in a dialog. Observed Linear (`research/linear-settings-observed.md` 1.6): Slack, Calendar, a notes tool and the git host. Permission: self only. States: loading, error with retry, expired (re-link). a11y: row buttons labelled with provider and action.
