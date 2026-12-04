# NetPulse network monitoring API

A small layered FastAPI application for registering network devices and recording an alert when a device changes from online to offline. This is an architecture exercise: probes are simulated and do not contact devices. SQLite stores devices and alerts in `netpulse.db` in the current working directory, so run commands from the project root. Data survives server restarts.

## Quick start (macOS)

Requires Python 3.11 or newer and Node.js/npm. Run these commands from the
project root. If `.venv-hands-on2` already exists, skip the first command.

```bash
cd "/Users/bhagatsi/simplilearn/projects/netpulse-capstone"
python3.12 -m venv .venv-hands-on2
source .venv-hands-on2/bin/activate
python -m pip install -r requirements.txt
```

If Python 3.12 is not installed, substitute your Python 3.11+ command. SQLite
is included with Python; no separate database server is needed.

Create a private configuration file and open it:

```bash
cp -n .env.example .env
open -e .env
```

Replace the two placeholders with **different private passwords**, each at
least 12 characters. For simple `.env` syntax use letters and numbers. Save
the file; never share or commit it. The optional JWT key can be left unset:
the application creates a private `.jwt_secret` file automatically.

In the first terminal, create the demo accounts and start the API:

```bash
python -m scripts.seed_users
python -m scripts.seed_users
python -m uvicorn app.main:app --reload
```

The second seed run skips existing users; changing `.env` later does **not**
reset their passwords. The usernames are `admin` and `viewer`. The database
and signing secret are local, ignored by Git, and must not be shared. Existing
devices and alerts are preserved. Stop the server with Ctrl+C.

Open a second terminal:

```bash
cd "/Users/bhagatsi/simplilearn/projects/netpulse-capstone/frontend"
npm install
npm run dev
```

Open [http://localhost:5173/](http://localhost:5173/) or the URL Vite prints.
Log in with `admin` and the admin password you chose to add devices and change
their status; `viewer` can read inventory and analytics but cannot change
them. Logging out, refreshing, or token expiry requires signing in again.
Vite forwards `/auth`, `/devices`, and `/analytics` to port 8000.

To test the API interactively, open [Swagger UI](http://127.0.0.1:8000/docs),
run `POST /auth/login` with your username and password, copy `access_token`,
and click **Authorize** to enter it. Do not share the token. Health and API
documentation are public; device, alert and analytics endpoints require a
valid token. Admin rights are required for writes.

## Verify

From the project root (the servers need not be running):

```bash
source .venv-hands-on2/bin/activate
python -m pytest -q
npm --prefix frontend run build
```

Tests use isolated databases. See [SECURITY_ASSESSMENT.md](./SECURITY_ASSESSMENT.md)
for security safeguards and limitations. This is a local learning project, not
a production deployment.

## Evidence and AI-assisted workflow

The complete Hands-on evidence is organized sequentially under [Evidence/](./Evidence/):

- `Evidence/01-Hands-on-1/` through `Evidence/09-Hands-on-9/`
- Every iteration has a README describing scope and exact evidence
- Screenshots, seed output, pytest/Django results and JSON response samples are grouped together
- Secrets, SQLite databases, JWTs, password hashes, `.venv`, and frontend build output are excluded

GitHub Copilot was used in VS Code Agent Mode to inspect the existing implementation, apply narrow source changes, diagnose test failures, validate builds, and prepare evidence. Changes were checked through source diff review, pytest, Django tests, React builds, Swagger/browser verification and secret exclusion checks.

## Independent Django lab

Hands-on 8 is in [netpulse-django/](./netpulse-django/) in the same Git
repository. It has a separate environment and database. For setup, login and
tests, follow its [README](./netpulse-django/README.md).

## Try the full workflow in Swagger

1. Sign in as `admin` in Swagger as described above. The exact counts below assume an empty database. Existing records persist:
   use fresh IDs and adjust the expected counts if you already have data. Do
   not delete the database unless you know its contents are disposable.
2. In `POST /devices`, register:

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

   Expect `201 Created`.
3. Register a second device using `POST /devices`:

   ```json
   {
     "device_id": "SW-102",
     "name": "Floor Switch",
     "device_type": "switch",
     "ip_address": "192.168.10.2",
     "status": "online"
   }
   ```

4. Run `GET /devices/summary`. Expect two total, two online, zero offline,
   and `["router", "switch"]` as the sorted unique device types.
5. In `PATCH /devices/{device_id}/status`, set `device_id` to `RTR-101` and submit:

   ```json
   { "status": "offline" }
   ```

   Expect `200 OK` and an offline device response.
6. Run `GET /devices/summary` again: expect one online and one offline.
7. Repeat the PATCH once. It remains `200 OK`, but does not create another alert.
8. Run `GET /alerts`. It should contain exactly one alert for `RTR-101`.
9. Run `GET /devices/{device_id}/probe` for `RTR-101`. The simulated result
   reports `reachable: true` and `simulated: true`; it does not change the
   device's offline status or create alerts.
10. Submit the `RTR-101` registration again to confirm `409 Conflict`. Try
    `GET /devices/{device_id}` or the probe with an unknown ID for `404`,
    and an invalid status such as `"unknown"` in a PATCH for `422`.

Restart Uvicorn, then run `GET /devices` and `GET /alerts`: the saved devices
and alert should still be present. Repeated walkthroughs with the same IDs
produce `409 Conflict` rather than creating duplicate devices.

`GET /health` should return `{"status":"ok"}`. Invalid device input (for example, a non-IPv4 address or an unsupported device type) returns `422 Unprocessable Entity`; a missing device returns `404 Not Found`.

## Architecture

- **Routes** (`app/routes/devices.py`) define the HTTP endpoints; centralized handlers in `app/main.py` translate service errors into HTTP status codes.
- **Service** (`app/services/device_service.py`) applies registration, not-found, and online-to-offline transition rules without depending on FastAPI.
- **Repository** (`app/repositories/sqlalchemy_device_repository.py`) maps the `DeviceRepository` protocol in `app/repositories/contracts.py` to SQLite rows. The original in-memory implementation remains available for isolated tests.
- **Database** (`app/db/database.py` and `app/db/models.py`) defines the tables and gives each request a session. The session commits once on success or rolls back on failure, so an offline status update and its alert are saved together.
- **Events** (`app/events.py`) creates the timestamped offline alert and stores it through the repository interface.
- **Models** (`app/models.py`) validate request/response data, including IPv4 addresses and allowed device/status values.
- **Probe** (`app/services/probe.py`) demonstrates asynchronous waiting; it never contacts a network device.

The application is a modular monolith: the layers are separate modules, but the API is run and deployed as one application. FastAPI builds `/openapi.json` from registered routes, their response metadata, and the Pydantic request/response models; Swagger UI at `/docs` renders that contract.

## Structured logging and request tracing

Application events are emitted as one JSON object per line. Each HTTP response
includes an `X-Request-ID`: a safe incoming value of 1-64 ASCII letters, digits,
underscores or hyphens is reused; missing or invalid values are replaced with a
generated ID. The same `request_id` is attached to route, service, alert,
error and `request_completed` events through logging context.

Example application event:

```json
{"event":"device_status_changed","level":"info","timestamp":"2026-11-30T12:00:00Z","request_id":"lab-trace-401","device_id":"RTR-401","status":"offline"}
```

`request_id` correlates all events from one HTTP request; `device_id` identifies
the network device involved. INFO records meaningful workflow events, WARNING
records handled 404/409 domain errors, and ERROR records unexpected failures
with exception type and stack frames. Completion records include the route
template, HTTP status and duration in milliseconds, without query strings.

Never log request bodies, credentials, tokens, personal data or whole exception
messages. The exact-key redaction processor masks top-level fields named
`password`, `token`, `api_key`, `authorization` or `secret`, regardless of case.
This is a last-resort safety net, not permission to log sensitive or nested
structures; callers must keep explicit log fields safe.

The API uses synchronous SQLAlchemy sessions inside FastAPI's ASGI application.
FastAPI runs synchronous route and dependency work in its worker thread pool;
this keeps blocking database calls off the event loop, with the trade-off of
thread-pool capacity and synchronous I/O rather than end-to-end async database
access. The probe remains simulated and asynchronous.

Run the API and inspect `/docs` as described above. To verify a supplied request
ID and response header, use:

```bash
curl -i http://127.0.0.1:8000/health -H 'X-Request-ID: lab-trace-401'
```

Search the server console for `lab-trace-401` to follow the JSON events for
that request. Uvicorn startup and access logs remain plain text; application
events are JSON.

## Device list filters and demo data

`GET /devices` keeps its JSON-list response and supports optional `status`,
`device_type`, and case-insensitive `search` filters. Search matches device IDs
and names. Results are ordered by `device_id` before pagination. Without
`limit` or `offset`, all matches are returned; `limit` must be 1-100 and
`offset` must be non-negative. Supplying an offset without a limit uses the
default page size of 20.

```text
GET /devices?status=offline
GET /devices?device_type=router
GET /devices?search=Cisco
GET /devices?limit=5&offset=5
```

Invalid pagination values return `422`. To add the 15 repeatable Hands-on 5
demo records, run this from the project root:

```bash
python scripts/seed_devices.py
```

The script uses deterministic `DEMO-` device IDs and skips a row if its ID,
name, or IP address is already present. It never replaces existing records; a
second run inserts zero devices and reports all existing demo rows as skipped.

## React dashboard

The React + TypeScript + Vite dashboard is in `frontend/` inside this repository.
It fetches `/devices` on page load and displays total, online and offline counts
plus the inventory table. Loading, empty and error states are included. There
is an admin-only Add Device dialog and status editing, and server-backed
search/status/type filtering. Pagination controls are not included.

Start FastAPI from the project root in one terminal:

```bash
source .venv-hands-on2/bin/activate
python -m uvicorn app.main:app --reload
```

In another terminal, from the same project root:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the URL printed by Vite, normally `http://127.0.0.1:5173/`. Its `/auth`, `/devices`
and `/analytics` proxies forward requests to FastAPI at `http://127.0.0.1:8000`, preserving the
existing endpoint and request-ID headers without needing CORS changes.

If another application occupies port 8000, start FastAPI with `--port 8001`
and start Vite with the matching target:

```bash
NETPULSE_API_TARGET=http://127.0.0.1:8001 npm run dev
```

On PowerShell use `$env:NETPULSE_API_TARGET="http://127.0.0.1:8001"` before
`npm run dev`. Vite automatically selects another port if 5173 is occupied.
Use the URLs printed by both servers. `NETPULSE_API_TARGET` is a server-only
proxy setting, not a credential. The proxy is for development; a production
host must forward `/auth`, `/devices` and `/analytics` to FastAPI separately.

Commit `frontend/` source, configuration and `package-lock.json` with the
backend. `node_modules/`, `dist/`, virtual environments, `.env` files and the
local SQLite database are intentionally ignored. After cloning, install the
Python and npm dependencies and run the seed script to recreate demo data;
the application source never contains a hardcoded inventory response.

See `evidence/hands-on-5/README.md` for the verified lab results and screenshots.

## Device management walkthrough

1. Sign in as `admin` and select **Add Device**. Enter a non-blank device ID and name, select Router,
   Switch or Server, and enter an IPv4 address. Initial status defaults to
   Online; Offline is also supported by the existing creation schema.
2. Submit the form. It sends `POST /devices` through the Vite proxy. On success,
   the form closes, feedback appears, and both full-inventory counts and the
   currently filtered inventory are refreshed. If the new device does not
   match active filters, use **Clear Filters** to see it.
3. Duplicate IDs return `409`; invalid input returns `422`. The dialog keeps
   entered values on errors and disables its controls while submitting.
4. Search names or device IDs using the backend's case-insensitive matching.
   IP-address search is not part of the current backend contract. Search is
   debounced by 250 ms; superseded requests are cancelled.
5. Choose Status and Device Type filters independently or combine them with
   search. Clear Filters resets all three controls. Empty results are explicit.
6. Total, Online and Offline cards always describe the full inventory, never
   just the filtered table. Use the status button to toggle a device. Refresh
   the browser and sign in again to confirm SQLite persistence.

The backend requires `device_id`, `name`, `device_type`, and `ip_address`;
`status` defaults to `online`. IDs are strings supplied by the caller, including
UUID-style values. Required names and IDs cannot be empty or whitespace-only.
Existing identifiers are not rewritten.

See `evidence/hands-on-6/README.md` for verification results and screenshots.

## Device and alert analytics (Hands-on 7)

`GET /analytics/devices` supplies full-inventory device totals and type/status
counts, total alerts, alert counts for every device (including zero), devices
with more than one alert, and the most recent alert per device, limited to ten
devices. Total alerts includes any orphaned alert rows; device-based joins only
include alerts whose `device_id` matches an existing device. SQLite stores
timestamps without timezone information; existing alert timestamps are UTC.

The dashboard fetches this endpoint separately from the filtered inventory.
Its device bars and alert sections use the API response, and refresh after a
device is registered. Search and filters affect only the inventory table.

To demonstrate repeat alerts using existing devices:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
```

Every invocation first creates a consistent SQLite backup next to
`netpulse.db` and prints its path. Four clearly marked demo alerts are inserted
only once; the second run reports four skipped. At least three existing
devices are required. No device or existing alert is changed. To remove only
the four marked demo messages (this also creates a backup first), run:

```bash
python scripts/seed_demo_alerts.py --cleanup
```

The database and its backups are ignored by Git and should not be submitted.
To restore a backup, first stop the server and preserve the current database
separately; then copy the chosen backup to `netpulse.db` explicitly. Restoring
replaces all data with the backup snapshot.

The analytics repository uses `COUNT` and `GROUP BY` for type/status totals,
a `LEFT OUTER JOIN` for zero-alert devices, an `INNER JOIN` with `HAVING` for
repeated alerts, and a window-function subquery with `ORDER BY` to find the
latest alert per device. On the current small database, `EXPLAIN QUERY PLAN`
for the outer join scanned the device primary-key index and used SQLite's
automatic covering index on `alerts.device_id`; no permanent index was added
without evidence of a benefit for this small lab. The repeated-alert query
scanned alerts and used the device primary-key index plus a temporary grouping
tree; the latest-alert window query scanned alerts and used a temporary sort.
At this scale, an index's write and storage costs are not justified by a
measured performance problem.

## Python runtime

Uvicorn is an ASGI server and FastAPI is the ASGI application it serves. ASGI
supports asynchronous endpoints, such as the simulated probe, while WSGI is
the older synchronous interface. The probe's synchronous database lookup is
run in a worker thread before the asynchronous wait, so it does not block the
event loop.
