# SkillVoyage AI: tourist booking site

A separate website for tourists. It finds verified local guides, sends a trip request, and lets
the tourist review a trip once the guide has completed it. It also has a guide inbox where a guide
accepts or declines requests and marks trips complete.

It uses the same API as the worker app (`src/skillvoyage/web/api.py`).

Accounts, ownership, guide linking and admin setup: [../docs/ACCOUNTS.md](../docs/ACCOUNTS.md).
`/signup` and `/login` serve travellers and guides; `/profile` contains personal settings,
`/trips` contains account-owned current/past bookings, `/guide-dashboard` contains the signed-in
guide's inbox, and `/admin` provides account and listing controls. The old `/guide-inbox` route
redirects to the guide dashboard. Use `VITE_WORKER_URL` for deployed cross-site links.

## Run it

Start the API first, from the project folder:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn skillvoyage.web.api:create_api --factory --host 127.0.0.1 --port 8000
```

Then, in a second terminal, from `tourist-web`:

```powershell
npm install
npm run dev        # http://localhost:5174
npm run build      # type-check and production build
```

The site calls the API through `/api`, which Vite forwards to port 8000, so no CORS setup is needed.

## Rules the site follows

- **Only verified guides appear in search.** A guide needs a passed exam badge.
- **The guide decides.** Nothing is accepted automatically.
- **Reviews need a completed trip.** A trip can be reviewed once.
- **Guides who answer within a day** count as reliable in the ranking.

## Not built yet

- **Email verification and password recovery.** Accounts currently use email/password sign-in.
- **Translation.** Requests are not yet translated into Sinhala or Tamil for the guide.
