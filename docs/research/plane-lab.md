# Plane reference lab (1 day, throwaway)

Purpose: learn from a real Linear-like open source tool. Not production, not a dependency.

## Which edition
Plane's default installer (`prime.plane.so`) now installs the **Commercial Edition**: free plan limited to **12 seats per workspace**. The **Community Edition** (AGPL v3) has no seat limit. For the lab either works; use Community to see the open code.

## Steps (Community, from Plane's docs: https://developers.plane.so/self-hosting/methods/docker-compose)
Requirements: Docker Desktop, 2 CPU, 4 GB RAM minimum (8 GB better). Use a scratch folder, not this repo.
```bash
mkdir plane-lab && cd plane-lab
curl -fsSL -o setup.sh https://github.com/makeplane/plane/releases/latest/download/setup.sh
chmod +x setup.sh
./setup.sh        # choose 1 (Install), then 8 (Exit)
# edit plane-app/plane.env: LISTEN_HTTP_PORT=8080, WEB_URL=http://localhost:8080, CORS_ALLOWED_ORIGINS=http://localhost:8080
./setup.sh        # choose 2 (Start)
```
Open http://localhost:8080, create the instance admin and a workspace ("God mode" at /god-mode).
Stop with `./setup.sh` -> 3. Backup -> 7. Remove everything when done: `docker compose down -v` in `plane-app`.

Expected containers: web, space, api, worker, beat-worker, proxy, redis, minio, postgres (9). Note the footprint: that is the "multi-service" cost vs our single binary plan.

## What to examine (write findings in `plane-notes.md`)
1. UX: issue create flow, keyboard shortcuts (compare with `08-keyboard-shortcuts.md`), views, cycles, modules, pages, analytics.
2. Data model: open `plane-app` Postgres (`docker compose exec plane-db psql`) and list tables. Compare with `11-data-model.md`.
3. API: REST at `/api/v1/`; generate an API token; compare resources, pagination, filters, webhooks. Feed ideas into API conventions doc.
4. Workflow: does it support required fields or transition rules? (expected: no, confirm).
5. Import: try its Jira/Linear/CSV importer to learn field mappings.
6. Performance: create 5k issues via API script; time list/filter/search; note CPU/RAM.
7. Embedding: can its UI be embedded in another app? (expected: no).
8. Admin: instance settings, auth providers, email.

## Exit criteria
Decision memo in `plane-notes.md`: what we copy, what we avoid, whether the end-of-Phase-1 checkpoint (see `06-competitor-analysis.md`) is likely to pass.
