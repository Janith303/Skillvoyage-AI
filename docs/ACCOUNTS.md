# Accounts and shared profiles

Both React sites use the same FastAPI application and the SQLite file selected by
`SKILLVOYAGE_DB`. Start the API once, then the worker site on port 5173 and the tourist site on
5174. Use the same hostname in both browser tabs (for example `localhost` on both). Browser
sessions are shared across these ports; switching between `localhost` and `127.0.0.1` changes the
cookie host and requires signing in again.

## Tourist

Create a traveller account at `/signup` on the tourist site. `/profile` contains personal details,
booking totals and profile settings. `/trips` separates current requests/accepted trips from
completed/declined history. Bookings belong to the signed-in account, so the same history appears
on another device after sign-in. Reviews remain limited to the owner's completed booking.

## Guide / worker

Create a guide account on either site's signup page; the same credentials work on both sites.
The worker home prompt still drives the experience/profile interview, placement and learning
roadmap. Its conversation is owned by the account. When discovery finishes, the new worker is
linked to that account and receives its public display name. `/profile` on the worker site resumes
the saved journey and shows active badges. `/guide-dashboard` on the tourist site contains only
that guide's requests, accepted trips and history. It replaces the old name picker.

Public search shows verified guides by default. Turning off **Verified guides only** also shows
workers still learning, labelled unverified. They cannot receive new bookings in a language until
they hold active exam-earned or administrator-approved verification in that language. Offline
practice does not issue badges.
Admins can hide a listing without removing the guide's access to existing bookings.

## Administrator

There is no public admin signup or default admin password. From the project root, create the first
administrator interactively in the configured database:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m skillvoyage.cli.create_admin
```

The command prompts for email, name and password; passwords are not placed in shell arguments.
Then sign in on the tourist site and open `/admin`.

The dashboard lists accounts and bookings, suspends/restores non-admin accounts, hides/publishes
guide listings, and links an unlinked guide account to an existing worker.

**Guide controls** includes every worker, including existing guides without linked accounts.
Select German, Russian or Chinese, choose a verified Level 1–3 and a validity period (30, 90, 180
or 365 days), add a reason and save to verify or adjust the level immediately. Use **Revoke
verification** to remove that language's verification and eligibility for new bookings. Changes
appear in search, public profiles, account badges and learning level gates on their next fetch.

Administrative adjustments replace the previous effective verification for that language. Old
credentials remain in storage as revoked records; exam scores, completed quests, and trip history
are preserved. Admin approval is labelled separately from exam-earned verification and has no
exam score. The history records the administrator, date, language, previous/new level and reason.
An admin may raise or lower a level, restore verification, or revoke it; a later passed exam can
earn new verification through the normal learning flow. Approval does not publish a hidden
listing or restore a suspended account.

For an **existing guide**, first create a guide account with the person's actual display name.
Before starting a new learning journey, an admin selects their existing worker in Accounts &
guides. Existing badges, progress and booking history stay on that worker. Any unowned saved
learning conversations for that worker are adopted by the linked account. A worker can be linked
to only one account. An account with a learning journey cannot be reassigned to another worker.

## Relations and migration

```text
accounts (tourist) ──< booking_requests >── workers
accounts (guide) ── worker_id UNIQUE ────── workers
accounts ──< account_sessions
accounts ──< account_intakes >── worker_intakes
workers ──< badges / language_progress / roadmap_items / sessions
```

Schema changes are additive on startup. Existing workers, bookings and learning progress are
retained. Pre-account bookings have a null tourist owner: admins and the assigned guide can still
see them, but they are not assigned to a new tourist merely because a name or browser ID matches.

Passwords use salted PBKDF2-SHA256 hashes. Browser sessions use random HttpOnly, SameSite=Lax
cookies; only token hashes are stored in SQLite. Sessions expire after seven days and logout
revokes them. Suspension revokes all sessions for that account. Ownership and role checks run on
the API, including audio and learning-session routes. Mutation requests require the application
header and an allowed Origin. Failed sign-in attempts are limited per client/email pair.

For HTTPS deployment, set `WEB_SECURE_COOKIES=1` and explicitly configure `WEB_ALLOWED_ORIGINS`.
Serve both sites/API under the same host for shared cookies. Different hosts can use the same
credentials but need separate sign-ins. Set `VITE_WORKER_URL` in the tourist frontend and
`VITE_TOURIST_URL` in the worker frontend to their deployed origins, then rebuild. Vite proxies are
development-only; the production web server must forward `/api` to FastAPI. This account release
does not include email verification, password recovery or social sign-in.
