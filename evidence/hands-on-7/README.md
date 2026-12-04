# Hands-on 7 verification

Verified with 15 seeded devices and four clearly marked demo alerts.

## Exact analytics totals

- Total devices: 15
- Online devices: 11
- Offline devices: 4
- Router: 5 total, 3 online, 2 offline
- Switch: 5 total, 4 online, 1 offline
- Server: 5 total, 4 online, 1 offline
- Total alerts: 4
- Repeated alert device: `DEMO-ACCESS-SWITCH-05`, 2 alerts

## Seed verification

- First device seed: inserted 15, skipped 0
- Repeated device seed: inserted 0, skipped 15
- Demo alert seed: inserted 4, skipped 0
- Each alert uses a `[NetPulse Hands-on 7 DEMO]` message.
- The alert seed creates a timestamped SQLite backup before writing.

## Evidence files

- `analytics.json`: exact repository analytics response
- `seed-output.txt`: device and alert seed output
- `pytest.txt`: backend test result
- `frontend-build.txt`: React production build result
