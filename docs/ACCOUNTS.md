# Accounts and shared profiles

The worker site (5173), tourist site (5174) and separate admin console (5175) share one
FastAPI service (8000) and the SQLite database selected by `SKILLVOYAGE_DB`.
Use the same hostname in all browser tabs, such as `localhost`, for shared guide sessions.

## Separate sign-ins

- Travellers register and sign in at `/signup` and `/login` on the tourist site.
- Guides register and sign in on the worker site, or through **Guide sign in** on the tourist
  site (`/login?role=guide`, `/signup?role=guide`). These use the same existing guide credentials.
- Traveller credentials are rejected at guide sign-in, and guide credentials are rejected at
  traveller sign-in. The API checks the requested role before issuing a session.
- The admin console accepts only its separate operator credentials: `admin` / `admin123`.
  Guide and traveller accounts cannot access admin routes or sign in as administrators.

Normal identities live in `accounts` and `account_sessions`; console identities live separately
in `administrators` and `administrator_sessions`. There is no normal admin signup or profile.
Console login/logout never replaces a traveller or guide session. Passwords are salted PBKDF2
hashes; only hashes of opaque session tokens are stored. Cookies are HttpOnly and SameSite=Lax.
Normal sessions expire after seven days; console sessions expire after eight hours. Suspension
revokes account sessions. Mutations require the application header and an allowed Origin.

## Travellers and reviews

`/profile` contains profile details and booking totals. `/trips` separates current bookings
from past trips. Bookings belong to the signed-in account; names or browser IDs cannot claim
another traveller's history. Guides can accept, decline and complete only their own bookings.

A traveller can review their own completed trip once. The review and the booking's reviewed
flag are saved in one transaction, with a unique booking reference. Coach-provider failures
do not lose or duplicate feedback. Ratings and comments appear on the public guide profile,
guide dashboard and admin console. Search cards show real averages and review counts.

## Guide profiles and publication

The worker prompt starts the discovery interview, placement and career roadmap. Its saved
conversation belongs to the guide account. Completing discovery links the worker identity
to that account; the guide's account name is the public display name. `/profile` on the worker
site resumes learning. `/guide-dashboard` on the tourist site shows that guide's booking inbox,
history and traveller feedback.

Public search, direct public profiles and new bookings require an enabled, listed **registered
guide** with active **Level 2 (Helper) or Level 3** verification. Level 1, expired, revoked,
unregistered and in-training profiles stay private. `verified_only=false` cannot bypass this
rule. Booking eligibility is checked in the requested language. Offline practice does not issue
badges. Hiding a listing preserves access to existing bookings and learning.

## Admin controls

Start the API, run `npm run dev` from `admin-web`, and open http://localhost:5175.
The API automatically configures the separate console operator; no creation command is needed.
`ADMIN_USERNAME` and `ADMIN_PASSWORD` can override the requested defaults.

**Guides & verification → Quick level approval** lists every registered SkillVoyage guide,
including learners who have not completed onboarding. Select the account, service town, work
type, language and level (default Level 2), add a reason, and approve. This creates or updates
the linked worker profile and grants verification immediately. Pending intakes are linked to
that same identity. Suspended accounts must be restored first; hidden listings must be
published separately in Accounts & profiles.

Detailed guide controls allow Level 1–3 changes, bounded validity periods, and revocation.
Administrative approval is labelled `source=admin`, with no fabricated exam score. The audit
history retains operator, date, reason, language and previous/new levels. Old credentials remain
as revoked records; exams, completed quests and bookings are preserved. Exam-earned credentials
still use the normal assessment flow. Approving Level 1 does not make a guide public.

The console also edits profiles, suspends/restores accounts, hides/publishes listings, inspects
learning conversations and sessions, and lists bookings and reviews. Existing workers can be
linked in Accounts & profiles before a new learning journey begins. Each worker can belong to
only one account; existing unowned intakes are adopted when linked.

## Relations and migration

```text
accounts (tourist) ──< booking_requests >── workers
accounts (guide) ── worker_id UNIQUE ────── workers
booking_requests ── review booking_id UNIQUE ── reviews
accounts ──< account_intakes >── worker_intakes
accounts ──< account_sessions
administrators ──< administrator_sessions
administrators ──< guide_admin_events >── workers
workers ──< badges / language_progress / roadmap_items / sessions
```

Schema migrations preserve existing data. Legacy normal admin-role rows are disabled and kept
only for old audit references. Pre-account bookings retain a null tourist owner; they are never
assigned to a new traveller based on a matching name.

## Empty startup and demo cleanup

The API no longer inserts sample workers, ratings or bookings on startup. To clean the original
synthetic workers from an older database, stop the API and run from the project root:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m skillvoyage.cli.clean_demo
```

This backs up the configured SQLite file under `.venv/backups/`, then removes original seed
profiles and their demo activity. Registered accounts, linked workers, owned intakes and real
bookings are retained. Synthetic fixtures remain only for offline tests and explicit demo tools;
they are not loaded into the React platform automatically.

For deployment, configure `WEB_ALLOWED_ORIGINS`, `ADMIN_ALLOWED_ORIGINS` and HTTPS cookies
(`WEB_SECURE_COOKIES=1`). Forward `/api` to FastAPI; Vite proxies are development-only.
Set the frontend `VITE_WORKER_URL`, `VITE_TOURIST_URL` and `VITE_ADMIN_URL` where applicable.
Account recovery, email verification and social sign-in are not included.
