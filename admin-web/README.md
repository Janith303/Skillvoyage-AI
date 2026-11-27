# SkillVoyage Admin Console

The administrator console is a separate React/Vite frontend. It manages both SkillVoyageAI and
the tourist booking website through the shared FastAPI API and SQLite database.

Start the API from the repository root:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn skillvoyage.web.api:create_api --factory --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd admin-web
npm install
npm run dev
```

Open **http://localhost:5175** and sign in with:

- Username: `admin`
- Password: `admin123`

The API initializes this dedicated operator automatically. No normal account signup or admin
creation command is needed. Administrator identities, sessions and cookies are separate from
traveller/guide accounts; signing in or out of the console does not switch either site's user.

The console includes platform totals, account/profile editing and suspension, worker linking,
guide verification/level controls, saved learning journeys and session transcripts, bookings,
and traveller reviews. Admin-granted verification remains labelled and audited.

Older admin-role customer rows are retired from normal login and hidden from account lists on
database startup. They remain stored only to preserve older audit history. Existing guide,
traveller, learning and booking records are retained.

Optional server configuration in the root `.env`: `ADMIN_USERNAME`, `ADMIN_PASSWORD`,
`ADMIN_ALLOWED_ORIGINS` (defaults to localhost/127.0.0.1 port 5175). Credentials are read only by
the API and stored as password hashes. Changing configured credentials takes effect after an API
restart and invalidates previous console sessions. Admin sessions last eight hours; user sessions
remain independent. `WEB_SECURE_COOKIES=1` enables HTTPS-only cookies.

Vite forwards `/api` to port 8000. Use `VITE_API_URL` for another API origin and
`VITE_WORKER_URL` / `VITE_TOURIST_URL` for deployed site links. Production hosting needs an API
proxy equivalent to the Vite development proxy. Run `npm run build` for a production build.

**Guides & verification → Quick level approval** lists all registered SkillVoyage guide accounts, including new learners. Enter the town, work type, language, level and reason. Level 2 (Helper) is the public minimum. Approvals apply immediately across both sites and do not invent exam scores. Detailed controls below can adjust or revoke verification.
