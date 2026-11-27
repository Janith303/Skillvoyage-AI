# SkillVoyage AI: frontend

React + TypeScript + Vite. The entry screen uses the supplied Argus reference's animated waves, glass panel, and typography, rebranded as **SkillVoyageAI** with a blue/cyan palette. Only the visual wave renderer is adapted; Argus runtime connections, BERT modes, uploads, and analysis features are excluded. The remaining sections describe the learning flow and backend contract.

## Setup

Requires Node 18 or newer (we have Node 24).

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173
npm run build      # type-check and production build
```

The app calls `/api` through Vite's proxy by default. To use a separate API origin, set
`VITE_API_URL` in `.env.local` and allow that frontend origin in `WEB_ALLOWED_ORIGINS`.

Start the conversational API in a second terminal from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[api,dev]"
.\.venv\Scripts\python.exe -m uvicorn skillvoyage.web.api:create_api --factory --host 127.0.0.1 --port 8000
```

By default, Vite proxies `/api` to `http://127.0.0.1:8000`; `VITE_API_URL` can override this. Configure the same proxy when serving a production build. The API uses the SQLite database selected by `SKILLVOYAGE_DB`, so conversations survive refreshes and server restarts.

With a provider key in `.env`, the Skill Profiler uses the configured model for intent extraction and text placement. Without a key, the UI explicitly labels a limited guided preview: it recognizes common English role descriptions (driver, market seller, homestay host, restaurant worker, and tour guide), clarifies an unrecognized role, and lets workers choose Other to enter and save their occupation. Other roles use general tourism quests. Guided mode only recommends provisional beginner practice; it cannot validate proficiency or pronunciation. No placement creates a badge.

Learning quests can play the AI customer's lines with gTTS and accept microphone answers through the configured Gemini or Groq speech-to-text provider. Voice input is enabled only when a compatible provider is configured; recordings are transcribed and the transcript is assessed. Timed exams remain typed so transcription latency cannot affect the answer limit. Speech playback needs network access the first time a line is generated; generated audio is cached.

## What is in the scaffold

| Path | Purpose |
|---|---|
| `src/App.tsx` | Routes, one per screen in this flow |
| `src/screens/` | Prompt entry, saved interview/profile, placement, roadmap, practice sessions, and tourist results |
| `src/components/` | Shared navigation, theme toggle, icons, and typed WebGL wave background |
| `src/styles.css` | Responsive dark/light palette, glass surfaces, and page layouts |
| `src/api/types.ts` | Shapes of the data the server returns |
| `src/api/client.ts` | One function per endpoint; all calls go through here |

## Who uses it

- **Worker:** a tuk-tuk driver, vendor, homestay host, restaurant worker, guide, or another tourism professional. Learns a language, proves it with an exam and gets a badge.
- **Tourist:** a German, Russian or Chinese visitor. Finds a verified local who speaks their language, and leaves a review.

Workers sign in with a guide account shared with the tourist site. `/profile` resumes the saved
learning journey and displays active language badges. Profile names and biographies are shared;
private contact details stay on the account. See [../docs/ACCOUNTS.md](../docs/ACCOUNTS.md) for
roles, existing-guide migration and admin setup. Use `VITE_TOURIST_URL` for deployed cross-site links.

---

## Entry: `/`

1. The home page has one free-text prompt, with no language picker, suggestions, or worker/tourist shortcuts. Enter submits; Shift+Enter adds a line.
2. “I'm a tuk-tuk driver and want to impress German customers” starts a worker interview. Job and target language are inferred on the server; missing information is asked rather than silently defaulted. Workers whose role is not listed can choose Other and enter their occupation, which is saved separately from the learning category.
3. `/worker?conversation=…` collects work duration, service areas, and local expertise, showing a self-described professional profile alongside the conversation. Refresh resumes the saved interview. Failed model calls preserve the last saved question and revision.
4. A complete beginner gets a Level 1 recommendation. Someone claiming prior knowledge answers three target-language questions before the profiler recommends a starting level. Placement questions can be played aloud in the target language, and spoken answers are transcribed when a speech-to-text provider is configured; typing remains available. Text placement is provisional, not a verified speaking qualification.
5. The existing catalogue and roadmap service build a job-specific roadmap. “Start your next quest” opens the existing speaking partner and speech coach; completed quests update the saved roadmap.
6. The theme toggle remembers the chosen appearance. Theme changes remount the canvas with an explicit palette; the light theme uses brighter surfaces and readable dark text. The background respects reduced-motion preferences and has a CSS fallback when WebGL is unavailable.

The endpoints implemented for this flow are `POST /onboarding`, `GET /onboarding/{id}`, `POST /onboarding/{id}/answers` (text + revision), `GET /onboarding/{id}/prompt-audio` (current placement question), `POST /onboarding/{id}/voice-answers` (placement transcription + revision), `POST /sessions` (quests and assessments), `GET /sessions/{id}`, `POST /sessions/{id}/answers`, `GET /search`, and `GET /health`. The broader contracts below remain the roadmap for the other screens.

### Career roadmap and coaching

After discovery, the worker sees a full career-learning dashboard: level navigation, selectable quest cards, saved progress, profile details, a personal coach, and an assessment at each level. Progress counts active required quests; skipped history and newly added optional coach practice do not increase the denominator, while completing coach practice can advance progress up to 100%. Level 3 is the final language assessment. Passing it completes the language path; it does not confer a professional guide licence or guarantee employment.

- The app language toggle supports English and Sinhala. The career journey interface and built-in level/quest descriptions are translated; custom profile details and coach-generated messages remain in their original language.
- `GET /onboarding/{id}/journey` returns unlocked levels, individual quests, exam eligibility/reasons, scores, badges, weak areas, and the saved next step.
- `POST /sessions` accepts `kind: quest` and an optional `roadmap_item_id`, or `kind: exam` and `level`. Existing unfinished activities resume rather than creating duplicates. Higher levels require the preceding level assessments; quest ownership and readiness are checked on the server.
- Typed assessment answers include `elapsed_seconds`. The server also measures from its persisted `answer_started_at`, so a refresh or false client duration cannot reset the 45-second answer window. Voice answers are available during placement checks and practice quests when a speech-to-text provider is configured; the profiler or Speech Coach receives the recognized transcript, not the original audio.
- In practice quests, each AI customer line stays in the target language and includes a saved pronunciation plus English and Sinhala meanings. The app language toggle chooses which meaning is shown; the original target-language line is still the only text sent to speech playback. Exams remain translation-free and pronunciation-free.
- Speech Coach feedback on activity answers follows the selected app language (English or Sinhala), rather than switching based on the worker profile.
- In guided mode, assessments are practice only: they can unlock the preview path, but never issue badges or update verified language levels. With a configured model, the existing examiner, rubric, pass mark, badge expiry, and retake rules apply.
- `POST /onboarding/{id}/coach` accepts `message`. The scoped agent reads the current job/language/level and weak areas, recommends an available quest, and can add explicitly requested suitable repeat practice. Its tools cannot grant badges or insert locked advanced quests. Coaching history is saved.

---

## Worker flow

### Step 1: Worker home (`/worker`)

The current worker screen derives the job and language from the prompt, gathers the worker's experience and local knowledge, and shows the saved profile and roadmap. The manual picker and extra actions below describe the broader planned dashboard contract:

- **Roadmap:** the ordered list of quests for that language, each with its status (pending, done or skipped) and how many tries.
- **Badges:** each badge with its level, score and expiry date.
- **Next step:** the Coach Planner's latest suggestion, with the reason it gave.
- **Actions**, each one a button:
  - **Interview** always available. Used to discover strengths.
  - **Placement check** available until the language has a placed level.
  - **Next quest** available when the roadmap has a pending quest.
  - **Exam** available only when the server says the worker is ready. If it isn't ready, show the server's reason (for example "finish every quest up to level 2 first") instead of hiding the button.

Choosing an action starts a session and moves to Step 2 with that session open.

### Step 2: Interview (`/worker/session/:id`, kind `interview`)

- The agent speaks first, in the worker's own language.
- The worker answers in a text box for now. Voice comes later.
- The conversation continues until the agent finishes the interview. This takes two or three answers.
- At the end, the screen shows the strengths the agent recorded, labelled **self-described**, and a button back to Home.

### Step 3: Placement check (`/worker/session/:id`, kind `placement`)

- The agent speaks in the target language, as a tourist would.
- The worker answers in the target language. Coach feedback is not shown during placement.
- At the end, the screen shows the level found (1 Welcome, 2 Helper, 3 Guide) and how sure the agent is.
- After the check, the roadmap exists. Go back to Home and show the new roadmap.

### Step 4: Quest (`/worker/session/:id`, kind `quest`)

- The agent speaks first, as a tourist in a situation that fits the worker's job.
- The worker can type an answer or record one in a practice quest. The server transcribes recordings into the conversation; the worker can play the customer's latest line aloud.
- After each answer, show the coach's feedback before the next line:
  - three scores (understandable, correct, polite), each out of 100%
  - a short feedback sentence in the worker's language
  - each mistake, with the wrong phrase, the correct phrase, an explanation and the pronunciation written in the worker's own script
- The tourist's next line follows. The difficulty changes by itself from the worker's answers, so show the next line without comment.
- The quest ends after about five answers, or when the agent ends the situation. The result screen then shows passed or not passed, and the Coach Planner's summary of what comes next.
- A failed quest stays on the roadmap as pending. Show "try again", not "failed".

### Step 5: Exam (`/worker/session/:id`, kind `exam`)

- The worker is taking a test. There is **no feedback during the exam**, and the tourist does not correct mistakes.
- Exam answers remain typed; microphone answers are limited to untimed practice quests.
- Each answer has a time limit of 45 seconds. Show a countdown as a guide. The server decides timeouts. If an answer is too slow, show "(answer discarded: too slow)" in the transcript.
- The exam ends when the agent ends it. The result screen then shows:
  - the total score out of 100 and the pass mark of 75
  - the score for each criterion
  - **if passed:** the new badge, with its level and expiry date
  - **if not passed:** the date the worker can try again (one day later), and the criteria that scored lowest
- The badge is shown **only** when the server reports it. Never show a badge the server did not return.

### Step 6: Back home after a session

- Every session returns to Worker home.
- The roadmap, badges and next step are reloaded, because the Coach Planner may have changed them.

---

## Tourist flow

### Step T1: Search (`/tourist`)

- The tourist picks a language and, optionally, a town.
- The screen lists the verified workers the server returns, in the server's order. Do not re-sort in the browser.
- Each result shows the name, job, town, verified level and score.
- Strengths the worker has not yet had confirmed by reviews are marked **self-described**.
- If there are no results, say so and suggest removing the town filter.

### Step T2: Worker card

- Opening a result shows the worker's badges, their strengths (with the same self-described label) and their recent reviews.
- A voice sample will go here later. For now, leave a placeholder.

### Step T3: Review

- The review form asks for a rating from 1 to 5 and an optional comment.
- The rule that reviews come only from completed bookings is enforced by the server. The frontend shows the server's message if a review is refused.
- After a review is accepted, show the Coach Planner's summary, for example "We added a directions quest for this worker."

Booking is not part of this flow yet.

---

## Session states (apply to every session)

```
Idle -> Starting -> Active (agent speaks) -> Waiting for answer -> Sending -> Active ...
                                                                       |
                                                                       v
                                                              Finished (show result)
```

- **Starting:** the session is being opened. Show a waiting message.
- **Active:** the agent has spoken. The answer box is enabled.
- **Sending:** the answer is with the server. Disable the answer box so the worker cannot send twice.
- **Finished:** the server returned a result. The answer box is removed. Show the result and a button back to Home.

If the server refuses a step, show its message as it is (for example "It is the agent's turn to speak" or "Retake cooldown: try again on ..."). Keep the session open so the user can recover.

---

## Rules for the frontend

These are part of the flow, not style suggestions.

1. **Never calculate anything in the browser.** Scores, pass or fail, badges, rankings and the roadmap all come from the server.
2. **Show only what the server returns.** Never show a badge, score or level the server did not send.
3. **Treat all text as plain text.** Worker and tourist words, and the agent's words, must never be rendered as HTML. Use text, not HTML injection.
4. **Label unconfirmed strengths as self-described** everywhere they appear.
5. **Hide coach feedback during exams and placement checks.** It appears only in quests.
6. **Disable the answer box** while the server is responding and after a session finishes.
7. **Keep the exam clock informational.** The server decides when an answer is too slow.

---

## Every screen needs these states

- **Loading:** while a request is in progress.
- **Empty:** when there is nothing to show yet (no roadmap, no badges, no search results).
- **Error:** when a request fails. Show the server's message when it has one, or a plain fallback when it doesn't.
- **Demo indicator:** a visible sign that the app is running against the demo data, so nobody mistakes it for live data.

---

## Backend contract

The endpoints the backend should provide. They are a proposal for the next build step, and the frontend types already follow them.

| Method | Path | Body or query | Returns |
|---|---|---|---|
| GET | `/workers` | none | `Worker[]` |
| GET | `/workers/{id}/state` | `?language=de` | `WorkerState` (worker, roadmap, badges) |
| POST | `/sessions` | `{ kind, worker_id, language?, level? }` | `TurnOutcome` (the agent's first line) |
| GET | `/sessions/{id}` | none | session status and transcript |
| POST | `/sessions/{id}/answers` | `{ text, elapsed_seconds? }` | `TurnOutcome` (feedback, next line or result) |
| GET | `/search` | `?language=de&town=Kandy` | `SearchResult[]` |
| POST | `/reviews` | `{ worker_id, language, rating, comment }` | `{ summary }` |

**Errors:** a rule the user broke returns a 4xx status with `{ "detail": "message" }`. The frontend shows the `detail` text. A failure inside the server returns a 5xx status.

The `LearningPlatform` class in `src/skillvoyage/orchestrator.py` handles session turns. Voice-answer requests are transcribed by the audio service and then sent through the same platform method; speech playback synthesizes the saved agent line.

---

## Open questions for the team

1. **Login:** none for now, or a simple pick-a-profile screen for the demo?
2. **Voice:** practice quests use browser recording and configured Gemini/Groq speech-to-text. Timed exams remain typed so transcription time cannot affect their deadline.
3. **Additional app languages:** should Tamil be added after English and Sinhala?
4. **Demo data:** do judges see the seeded workers, or should they be able to create a new worker?
