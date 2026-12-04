# NetPulse Django

This is the independent Hands-on 8 Django implementation of the NetPulse
scenario. It has its own SQLite database and does not import, read, or change
the earlier FastAPI/React application or its `netpulse.db`. The
`netpulse-django/` directory lives inside the same Git repository as the
FastAPI project, so its source can be pushed together.

## Setup

Requires Python 3.11 or newer. From this directory:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_devices
```

Use your installed Python 3.11+ command if it is not `python3.12`. On Windows
PowerShell activate the environment with `.venv\Scripts\Activate.ps1`. If the
environment and dependencies already exist, activate it without recreating it.
SQLite is included with Python; no separate server is needed.

This is a local development configuration, not a production deployment.
`DEBUG` is enabled. By default Django generates a temporary secret key at
startup; admin sessions will be signed out when the server restarts. To keep
sessions across restarts, set a private `DJANGO_SECRET_KEY` environment
variable before starting the server; do not commit or share the value. Review
Django's deployment checklist before any production use.

## Create an admin user and run

From this directory with the environment active, create your own superuser
interactively. Never share or commit its password:

```bash
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Open [http://127.0.0.1:8085/](http://127.0.0.1:8085/) for the overview,
[http://127.0.0.1:8085/devices/](http://127.0.0.1:8085/devices/) for inventory,
or [http://127.0.0.1:8085/admin/](http://127.0.0.1:8085/admin/) for Django
Admin. Stop the server with Ctrl+C. If port 8085 is occupied, choose another
free port in the command and URL.

Log in to Admin with the superuser you created. Under **Devices**, use Add,
Change, and Delete to manage devices. Admin supports ID/name/IP search and
type/status filters. The dashboard's **Add Device** button opens the Admin
creation page and requires login.

## Demo data and tests

```bash
python manage.py seed_devices
python manage.py seed_devices
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
```

On an empty database, the first seed creates 15 devices and the second creates
zero. The dashboard then shows 15 total, 11 online, 4 offline, and 5
locations. The command uses `get_or_create` with device ID: if a demo ID
already exists, it is left unchanged. Other existing records also remain;
actual counts can therefore differ. The database is `db.sqlite3` in this
project directory and persists across server restarts. It and credentials
must not be committed or submitted.

Inventory search matches name, ID, IP or location case-insensitively. Apply
type and status filters together with search; **Clear filters** returns to the
full inventory. Counts on the overview always reflect all records.

## Django ORM and MTV

`netpulse_django` is the project (configuration, database and root URLs);
`devices` is the application (model, Admin, views, templates and command).
The request flow is browser -> URL -> view -> model/ORM -> SQLite -> template
-> browser. Django's ORM translates model queries into SQL, while templates
render the returned data on the server.

Try these in `python manage.py shell`:

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Offline")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="router")
```

`all()` fetches device rows; `count()` translates to a SQL count; `filter()`
adds SQL conditions; `__icontains` is a case-insensitive substring match.
Changes to models require `python manage.py makemigrations` followed by
`python manage.py migrate`. Tests use a separate temporary database.

## Submission evidence

Capture the Admin Devices screen and CRUD controls, overview counts, inventory
search and type/status filters, the Add Device destination, both seed runs and
the passing `python manage.py test` output. Do not include passwords, secrets
or the SQLite database.
