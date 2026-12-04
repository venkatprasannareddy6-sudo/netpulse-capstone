# Hands-on 7 evidence

## Scope

Advanced SQLite/SQLAlchemy analytics and repeatable demo alert records.

## Evidence

- `analytics.json`: device totals, grouped type counts, total alerts, repeated alert devices, and latest alerts
- `seed-output.txt`: idempotent device and alert seed output
- `pytest.txt`: backend pytest result
- `frontend-build.txt`: React production build result

## Key demo result

A fresh 15-device demo inventory produced 11 online and 4 offline devices. Demo alerts remain marked and repeatable, and repeated seeding does not duplicate them.
