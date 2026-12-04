# Hands-on 8 verification

Hands-on 8 uses the independent `netpulse-django/` project. It does not import or access the FastAPI SQLite database.

## Validation

- Django tests: 9 passed
- Fresh-seed inventory: 15 devices, 11 online, 4 offline, 5 locations
- Repeated seed: no duplicate device IDs
- Django Admin and server-rendered dashboard verified

Evidence screenshots are included in this folder.
