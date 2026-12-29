# Northstar Android PWA implementation plan

Status: planning branch; not deployed or tested.

## Constraints
- Preserve current desktop UI, agents, Google Drive/Sheets and Gmail integrations.
- Do not use SheetDB or Lovable.
- Do not expose OAuth credentials or private job data in browser bundles.
- Existing 127.0.0.1:8102 is local-only; Android requires secure HTTPS hosting and authenticated API access.

## Delivery
1. Locate the actual current desktop UI source and runtime (not established in this repository yet). Inventory routes, backend endpoints and authentication.
2. Add responsive viewport and mobile navigation; keep desktop layout unchanged.
3. Add installable PWA manifest, 192px/512px icons, service worker and offline fallback. Never cache sensitive job/application data by default.
4. Deploy frontend and required API to HTTPS host, with secure authentication and authorization. Confirm cloud scheduler remains independent of user's laptop.
5. Test Android Chrome: install, login, dashboard, job actions, resume downloads, logout, and connectivity recovery.
6. Add notifications only after explicit opt-in and delivery verification; email remains fallback.

## Acceptance criteria
- Desktop regression checks pass.
- Android layout usable at 360px viewport.
- Job actions persist to existing source of truth.
- No secrets in client code; no unauthorized data access.
- Installable from Android Chrome; working from mobile network with laptop off.

## Blocker
The repository's active UI implementation and deployment target must be identified before coding or claiming functionality.
