# A04 Frontend architecture

`draqen-ui` is a React 19 + Redux Toolkit app shipped as the custom element `draqen-app` (ADR-003, F26, `design-system.md`). It runs inside a Shadow DOM, owns its own React, and talks to the host only through attributes, properties and `draqen:*` events.

## 1. Host, element and bundle

```mermaid
flowchart TB
  subgraph host["Host page (dashboard React 17, Angular, plain HTML)"]
    hauth["Host sign-in<br/>Firebase SDK"]
    hrouter["Host router<br/>base-path + route"]
    hcss["Host CSS variables<br/>draqen-accent, density, font, radius ..."]
  end

  subgraph el["draqen-app custom element (main.js, 6 KB gz, no React)"]
    attrs["Attributes<br/>api-url, workspace, route, base-path,<br/>mode, locale, theme, storage, offline"]
    props["Properties<br/>tokenProvider, hostTheme, features, linkHandler"]
    evts["Events (composed)<br/>draqen:ready, navigate, auth-error,<br/>unread, mode, signed-out"]
    subgraph sh["Shadow root (open)"]
      root["dq-root<br/>React 19 createRoot"]
      layer["dq-layer-root<br/>modals, popovers, toasts portal here"]
      css["Constructable stylesheets<br/>tokens.css, base.css, components"]
    end
  end

  boot["app/boot.js<br/>dynamic chunk"]
  worker["Sync worker<br/>Web Worker + IndexedDB"]
  api["Draqen API /v1"]

  hauth -->|"tokenProvider"| props
  hrouter -->|"route"| attrs
  hcss -->|"cross shadow boundary"| css
  evts --> hrouter
  el -->|"lazy import on first mount"| boot
  boot --> root
  root --> worker
  worker <--> api
  root -->|"mutations, queries"| worker
```

Modes: `embedded` (fills host area), `fullscreen` (top layer popover), `standalone` (own login view, history router, PWA, service worker). An optional **iframe mode** serves the same bundle at `/embed` with a postMessage bridge and origin allow-list for untrusted hosts.

## 2. Module layers inside `src/`

```mermaid
flowchart TB
  subgraph feat["src/features/name (owned per feature doc)"]
    f1["issues, issue-detail, board, projects, cycles,<br/>inbox, admin-*, customers, kb, docs, dashboards ..."]
    f2["feature.js: routes, entities, shortcuts.json, i18n"]
  end

  reg["src/features/index.generated.js<br/>GENERATED registry"]

  subgraph plat["src/platform (F26)"]
    shell["shell<br/>Sidebar, TopBar, layouts: Staff, Customer, Phone"]
    router["router<br/>memory router, guards, prefetch, base-path"]
    keymap["keymap and command menu"]
    store["store<br/>RTK entity slices, selectors, RTK Query"]
    sync["sync client<br/>facade, rpc, wire"]
    query["query<br/>local filter AST engine"]
    theme["theme and i18n runtime"]
    chrome["chrome<br/>toasts, offline banner, conflict dialog"]
    perf["perf and telemetry"]
  end

  kit["src/ui-kit<br/>own primitives: layer root, focus, positioner,<br/>DnD, virtual list + floating-ui"]
  gen["platform/api/generated<br/>OpenAPI SDK"]

  f1 --> f2
  f2 -->|"registered at build"| reg
  reg --> shell
  feat -->|"imports only platform barrel and ui-kit"| plat
  feat --> kit
  shell --> router
  shell --> keymap
  shell --> store
  store --> sync
  store --> query
  sync --> gen
  plat --> kit
  theme --> kit
```

## 3. Boot sequence

```mermaid
sequenceDiagram
  autonumber
  participant H as Host page
  participant E as draqen-app element
  participant B as app/boot.js
  participant W as Sync worker
  participant A as API
  H->>E: set tokenProvider, api-url, route
  E->>E: attachShadow, adopt stylesheets
  E->>B: dynamic import
  B->>B: createRoot, Providers, store, router
  B->>W: start engine (leader tab lock)
  W->>W: open IndexedDB draqen:workspace:user
  alt local data present
    W-->>B: hydrate memory from IDB
    B-->>E: first usable render
  else first ever load
    W->>A: GET /v1/sync/bootstrap (parallel chunks)
    A-->>W: snapshot + last_sync_id
    W-->>B: skeleton then data
  end
  E-->>H: draqen:ready
  W->>A: GET /v1/sync?since=last_sync_id
  A-->>W: delta packets
  B-->>H: draqen:navigate on route change
```

## 4. Routing, theming and i18n

```mermaid
flowchart LR
  subgraph routing["Routing"]
    hr["Host sets route"] --> ir["Internal memory router"]
    ir --> guard["Guards<br/>token, membership, permission atom"]
    guard --> lazy["Lazy feature chunk<br/>prefetch on hover or idle"]
    ir -->|"every transition"| nav["draqen:navigate<br/>path, fullPath, replace"]
  end

  subgraph theming["Theming"]
    hin["Host input surface<br/>10 draqen-* properties + color-scheme"] --> map["Map into dq-* tokens on :host"]
    brand["Workspace branding<br/>accent, logo"] --> map
    prefs["User prefs<br/>theme, density"] --> map
    map --> comps["ui-kit components"]
  end

  subgraph i18n["i18n"]
    loc["locale attr, user pref,<br/>workspace default"] --> cat["ICU catalogs<br/>lazy per language"]
    ovr["ui_string_overrides and terminology<br/>Issue to Ticket"] --> cat
    cat --> comps2["t() in every component"]
  end
```

## 5. Customer and staff shells

```mermaid
flowchart TB
  me["GET /v1/me<br/>member_type, navigation.mode, permissions, realtime"]
  me -->|"internal"| staff["StaffLayout<br/>full sidebar, command menu, all features"]
  me -->|"customer or guest"| custl["CustomerLayout<br/>portal pages, small scope, server-driven lists"]
  me -->|"narrow viewport"| phone["PhoneLayout"]
  staff --> store1["Sync store<br/>team scoped bootstrap"]
  custl --> store2["Sync store<br/>minimal scope, no internal data"]
```

## Legend

| Item | Meaning |
|---|---|
| `draqen-*` | Documented host input surface (10 properties) |
| `dq-*` | Internal design tokens, never read from the host |
| Shadow root | CSS and DOM encapsulation, **not** a security boundary |
| Portal | Overlays go to the nearest layer root, never `document.body` |

First-load budget is 180 KB gzip (CI `size-limit`). Feature sessions edit only `src/features/<name>/`; the platform and element are owned by F26.
