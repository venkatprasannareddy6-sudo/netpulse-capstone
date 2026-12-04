# Hands-on 9 evidence

The screenshots show the running React application against a **separate test
database**, not the learner's live inventory:

- [Login](./login.png)
- [Admin dashboard](./admin-dashboard.png)
- [Viewer read-only dashboard](./viewer-dashboard.png)

In the isolated database, seeding ran twice: the first run created two users,
and the second skipped both. Both logins succeeded. Automated API tests
confirmed missing/invalid tokens return 401, viewer writes return 403, and
admin registration and status updates work. Browser checks confirmed admin
registration and status changes, viewer read-only controls and search, logout,
refresh requiring login, and a mobile-sized login screen.

The FastAPI pytest suite, React production build and separate Django tests
passed. The learner's original 21 devices and 5 alerts remained unchanged
when the users table was added. The live users table is empty until the
learner supplies private passwords and runs the seed command described in the
[root README](../../README.md).

## Additional exact output

- [Live permission results](./live-permissions.txt)
- [Isolated user seed output](./seed-users.txt)
- [Backend pytest result](./pytest.txt)

Do not add real credentials, JWTs, password hashes or SQLite files to evidence.
