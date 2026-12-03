# NetPulse

NetPulse is a modular FastAPI application for registering devices, tracking their online status, and listing offline alerts. It uses a SQLite repository that implements the `DeviceRepository` protocol.

## Run

Install the requirements and start the development server from the project root:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is served at `http://127.0.0.1:8000`. Interactive Swagger documentation is available at `/docs`, with the generated OpenAPI document at `/openapi.json`.

To run the dashboard, leave the API running and start the frontend in another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite. Its development proxy forwards `/api/devices` to the FastAPI `/devices` endpoint. Run `npm run build` in `frontend` to type-check and build the dashboard.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports async endpoints such as the simulated probe, unlike the older synchronous WSGI interface. In this small lab, the async probe performs a synchronous SQLAlchemy lookup, which can block the event loop; production code should offload the lookup or use an async database driver.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/devices` | Register a device. Device types are `router`, `switch`, or `server`; `ip_address` must be IPv4; status defaults to `online`. |
| `GET` | `/devices` | List registered devices. |
| `GET` | `/devices/{device_id}` | Retrieve a device. |
| `PATCH` | `/devices/{device_id}/status` | Set status to `online` or `offline`. |
| `GET` | `/devices/summary` | Return device totals, status counts, and sorted unique device types. |
| `GET` | `/devices/{device_id}/probe` | Run a deterministic simulated probe; it does not contact a real device or change saved status. |
| `GET` | `/alerts` | List saved alerts. |
| `GET` | `/health` | Return `{"status":"ok"}`. |

An offline alert is created only when an existing device changes from `online` to `offline`. Registering a device as offline or setting an already-offline device offline again does not create another alert.

New device IDs are assigned sequentially starting at `RTR-201`. Existing UUID device IDs are migrated to this format on startup. Device and alert data are stored in `netpulse.db` and persist across application restarts. The database is created on startup.

Structured logs apply a last-resort redaction to exact top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret`, regardless of case. Developers must still avoid logging complete request bodies, personal data, or nested sensitive structures; the redactor does not recursively inspect nested values.

## Logging and Request IDs

Application events are emitted as one JSON object per line. For example, an online-to-offline transition can produce:

```json
{"event":"device_status_changed","level":"info","request_id":"lab-trace-401","device_id":"RTR-204","previous_status":"online","new_status":"offline","timestamp":"2026-12-01T04:54:05.064954Z"}
{"event":"offline_alert_created","level":"info","request_id":"lab-trace-401","device_id":"RTR-204","timestamp":"2026-12-01T04:54:05.064556Z"}
{"event":"request_completed","level":"info","request_id":"lab-trace-401","method":"PATCH","path":"/devices/{device_id}/status","status_code":200,"duration_ms":18.06,"timestamp":"2026-12-01T04:54:05.079096Z"}
```

`request_id` correlates log events for one HTTP request. A valid `X-Request-ID` is echoed in the response; a missing or invalid value is replaced with a generated ID. `device_id` identifies a stored device and remains the same across requests. One request may refer to a device, while a device may appear in many requests.

`INFO` records normal workflow events and request completion. `WARNING` records handled domain errors such as a missing or duplicate device. `ERROR` records unexpected request failures with a sanitized stack trace before the exception is re-raised. Do not log full request bodies, personal data, credentials, tokens, connection URLs, or nested sensitive structures. Redaction is a last-resort mask for exact top-level sensitive field names, not permission to log unsafe data.

The API uses FastAPI on ASGI, but its SQLAlchemy session and repository operations are synchronous. A synchronous database lookup can block the event loop while it runs; for this lab that keeps persistence simple, while higher-throughput async applications should offload blocking work or use an async database driver.

## Development

Run the test suite from the project root:

```bash
pytest -q
```

Run the sequential-versus-concurrent async probe demo:

```bash
python -m examples.async_probe_demo
```