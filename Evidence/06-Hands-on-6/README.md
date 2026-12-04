# Hands-on 6 verification

Verified on 2026-12-02 in the existing NetPulse repository.

## Backend

- Baseline: 31 passing tests.
- Required-field probe confirmed blank device names and IDs were accepted.
  The request model now rejects empty and whitespace-only values without
  changing valid IDs, endpoints, SQLite schema or earlier responses.
- Complete suite after the fix and added coverage: **40 passed, 1 warning**.
- The existing non-blocking warning is Starlette's httpx TestClient deprecation.
- Isolated tests cover required-field validation, invalid IP/type/status,
  registration persistence, duplicate 409, combined filters and empty results.
- Earlier filter, ordering, pagination, alert and tracing tests still pass.

## Live registration

- Before: 19 total / 14 online / 5 offline.
- Registered RTR-106, Chennai-Edge-Router, router, 192.168.80.10, online.
- React POST returned 201 with X-Request-ID.
- Form closed, success feedback appeared and inventory/cards refreshed.
- After: **20 total / 15 online / 5 offline**, with 20 rows after browser reload.
- Duplicate submission returned 409 and displayed:
  `Device RTR-106 already exists.` No duplicate row was saved.
- Existing devices and all 15 seeded records remain. No database was reset.
- Final Swagger walkthrough registered SW-106, Bengaluru-Access-Switch,
  switch, 192.168.80.11, online, with a 201 response.
- Final saved dashboard: **21 total / 16 online / 5 offline**, with 21 rows.

## Search and filters

- Search Chennai: one matching router.
- Offline: five offline rows.
- Router: eight router rows.
- Combined Chennai + Online + Router: one matching row.
- Combined Chennai + Offline + Router: explicit no-match state.
- Search NoSuchDevice: explicit no-match state.
- Clear Filters resets all controls and restores 20 rows.
- Summary counts stay **20 / 15 / 5** across all filters and empty results.
- After the Swagger addition, the saved search/filter screenshots retain the
  final full-inventory summary of **21 / 16 / 5**; Clear Filters restores 21 rows.
- Query values are passed to GET /devices; React does not filter table records.

## UI safety and build

- Required inputs and IPv4 validation run before submission.
- Dialog opens focused on Device ID and uses native modal keyboard handling.
- Submission disables fields and shows Adding Device.
- Browser-only intercepted 503 and network failure show recoverable errors;
  they do not add records or change the live database.
- React TypeScript check and Vite production build succeed.
- No pagination UI, status editing, authentication or new API endpoints.
- Screenshots in this folder capture the dashboard, registration form and
  filter states. Source, configuration and evidence stay inside this repo.
- Standalone Chromium checked a 390 px mobile viewport: document width 390 px,
  dialog width 352 px, with no page overflow.

## Session URLs

Backend: http://127.0.0.1:8001/docs

Dashboard: http://127.0.0.1:5174/

The usual ports are occupied by other applications and were left untouched.
Vite uses NETPULSE_API_TARGET=http://127.0.0.1:8001 for this session; its
checked-in default still targets the lab's backend port 8000.