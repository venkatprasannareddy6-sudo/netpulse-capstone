# Hands-on 5 verification

Verified on 2026-12-02 against the existing NetPulse project database.

## Backend and seed

- Backend suite: `31 passed, 1 warning`. The existing warning is Starlette's
  deprecation notice for its httpx-based TestClient; tests remain passing.
- Original seed execution on 2026-11-30: `Inserted 15 demo devices; skipped 0.`
- Second execution: `Inserted 0 demo devices; skipped 15.`
- Both reruns on 2026-12-02: `Inserted 0 demo devices; skipped 15.`
- Current inventory: 19 devices, 14 online, 5 offline.
- All 15 dataset rows remain, along with RTR-101, RTR-401, SW-102 and SW-104.
- Existing endpoints and the request-ID header are preserved.

## Frontend

- `npm install`: successful; npm audit reported zero vulnerabilities.
- `npm run build`: TypeScript check and Vite production build succeeded.
- Browser GET `/devices` through Vite: HTTP 200 with `X-Request-ID`.
- Summary counts: 19 / 14 / 5, calculated from the returned records.
- Table rows: 19 before and after browser refresh.
- Browser-only intercepted empty response: three zero counts and empty state.
- Browser-only intercepted HTTP 503: accessible error state.
- Browser-only delayed request: loading state and placeholder counts.
- Restoring real requests returns the persisted 19-row inventory.
- Mobile layout has no document overflow; the inventory table scrolls locally.
- No mocked records or failure endpoints were added to application source.

## Session URLs

Ports 8000 and 5173 were already in use by other applications and were left
untouched. This verification used FastAPI at `http://127.0.0.1:8001` and Vite
at `http://127.0.0.1:5174`, with `NETPULSE_API_TARGET` pointing to port 8001.
The checked-in Vite default still targets the lab's FastAPI port 8000.

Dashboard and Swagger screenshots are saved alongside this report.