# NetPulse Django

Independent Django implementation of the NetPulse network-monitoring scenario. It uses Django ORM, SQLite, Django Admin, server-rendered templates, and plain CSS.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Open:

- Dashboard: http://127.0.0.1:8085/
- Inventory: http://127.0.0.1:8085/devices/
- Django Admin: http://127.0.0.1:8085/admin/

## Seed demo devices

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The first run creates 15 devices. The second run creates 0 additional devices because it uses `get_or_create` with `device_id`.

On a fresh database the dashboard reports 15 total, 11 online, 4 offline, and 5 locations.

## Validation

```bash
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test
```

## MTV flow

Browser request -> URL route -> Django view -> Device ORM query -> SQLite -> Django template -> browser response.

This project does not access or import the separate FastAPI/React NetPulse database.
