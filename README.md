# SkillVoyage AI

An agentic platform that takes a Sri Lankan tourism worker (tuk-tuk driver, vendor, homestay host,
guide) from their real language level to a verified spoken skill, and then connects them to
tourists through a separate booking site. Competition build for INNOHACK 26, Team Alpha.

Languages taught: German, Russian and Chinese. Explanations are planned in Sinhala and Tamil.

Rules for contributors: [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md)

Shared accounts, profile pages and role dashboards: [docs/ACCOUNTS.md](docs/ACCOUNTS.md).
Tourists create traveller accounts; workers create guide accounts. The same identity connects
learning progress, verification and bookings across both sites. Administration is a third frontend
in `admin-web/`, with its own console login: username `admin`, password `admin123`.

## What is in the repo

| Part | Folder | What it is |
|---|---|---|
| Agentic platform | `src/skillvoyage/` | Agents, rules, memory, roadmap, exams, ranking, booking rules |
| API | `src/skillvoyage/web/api.py` | One FastAPI app used by both websites |
| Worker site | `frontend/` | React app: onboarding, roadmap, quests, exams (SkillVoyageAI) |
| Tourist booking site | `tourist-web/` | React app: find a verified guide, request a trip, review (Trust Guide) |
| Admin console | `admin-web/` | Separate frontend: manage accounts, guides, learning, bookings and reviews |
| Tests | `tests/` | Offline learning, account, booking and API checks (no API key needed) |

The tourist site's name is set in one place, `tourist-web/src/brand.ts`.

## Quick start (Windows PowerShell)

You need Python 3.12 or newer, and Node.js 18 or newer. Run all commands from the project folder.

**1. Set up Python once:**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install openai python-dotenv gTTS fastapi uvicorn httpx pytest ruff mypy streamlit
```

**2. Start the API** (keep this terminal open):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn skillvoyage.web.api:create_api --factory --host 127.0.0.1 --port 8000
```

Check it is running: http://127.0.0.1:8000/health should answer `{"status":"ok", ...}`.

**3. Start the worker site** (second terminal):

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

**4. Start the tourist site** (third terminal):

```powershell
cd tourist-web
npm install
npm run dev
```

Open http://localhost:5174

**5. Start the admin console** (fourth terminal):

```powershell
cd admin-web
npm install
npm run dev
```

Open http://localhost:5175 and sign in with username `admin` and password `admin123`.
The API creates the console operator automatically, separately from all traveller/guide accounts.

All three frontends reach the same API through `/api`, forwarded to port 8000 by Vite.

Traveller and guide sign-ins are separate and checked by the API. Use **Guide sign in** on the tourist site for the same guide account used in SkillVoyage. Guides become public at active **Level 2 (Helper)** verification or above. In the admin console, **Guides & verification → Quick level approval** approves registered guides without completing each learning step.

New databases start empty. To clean original sample guides from an older database (with an automatic backup), stop the API and run `.\.venv\Scripts\python.exe -m skillvoyage.cli.clean_demo` with `PYTHONPATH=src`. See [accounts documentation](docs/ACCOUNTS.md).

## Settings (`.env`)

Create a file called `.env` in the project folder. Only the lines you need are required, and the
file is git-ignored, so keys are never committed.

```
# Models (any one provider with a key is enough)
GEMINI_API_KEY=your-key
GEMINI_MODEL=gemini-3.5-flash-lite
OPENROUTER_API_KEY=your-key
OPENROUTER_MODEL=nvidia/nemotron-3.5-lightning:free
GROQ_API_KEY=your-key
DASHSCOPE_API_KEY=your-key

# Which providers to try, in order. Use a single space to force the offline model.
LLM_PROVIDER_ORDER=gemini,openrouter,groq,qwen

# Seconds between model calls. Free tiers allow only a few calls a minute.
LLM_MIN_INTERVAL_SECONDS=4

# Demo only: show local routes that a guide has not checked yet (the assistant says so).
SHOW_DRAFT_KNOWLEDGE=1
```

With no key set, or with `LLM_PROVIDER_ORDER` set to a single space, the API runs the **offline
model**. Every screen and rule still works. The offline model's words are canned, so use a real
model to judge the quality of the language.

Free-tier limits change often. If a model answers "busy" or "rate limit", wait a minute or switch
to another provider in `LLM_PROVIDER_ORDER`.

## How the platform works

One supervisor and four specialists share one memory (SQLite). Every agent is the same small loop
(`agents/base.py`): the model picks a tool, the code runs it, and the result goes back to the model.
`orchestrator.LearningPlatform` is the single entry point the API calls.

- **Onboarding** (`services/intake.py`, `agents/intake_profiler.py`): a conversation that finds the
  worker's work, goals and language experience.
- **Placement and roadmap:** a spoken check places the worker at a level. The Coach Planner builds a
  personal roadmap from that level.
- **Quests** (`services/sessions.py`): an AI tourist speaks in a job-matched situation. The difficulty
  follows the answers, and the Speech Coach gives feedback with pronunciation.
- **Exams:** a fresh situation, a 45-second limit per answer, and no feedback until the end. Code,
  not the model, decides the score and the pass.
- **Coaching** (`agents/learning_coach.py`): answers questions about the roadmap and adds practice.
- **Booking** (`services/bookings.py`): a tourist requests a verified guide. The guide accepts or
  declines, marks the trip complete, and only then can the tourist review it.
- **Assistant and local knowledge** (`services/assistant.py`, `services/knowledge.py`): answers
  come from checked local routes only. This is retrieval first, so the model never invents a route.

Rules are plain code, not prompts, so no model can bend them: turn order, the exam time limit,
difficulty moving one step at a time, exam eligibility (every quest done, one exam at a time,
retake cooldown), a pass mark of 75, exam badges from `ExamService` on an ended exam, ranking weights
40/30/15/15, a 12-month badge expiry, and reviews only after a completed trip. Anything a user or
tourist types is passed to the agents as untrusted data (`safety.py`).

Admins can also grant, adjust or revoke a guide's language verification in the separate console's
**Guides & verification** section. These approvals are labelled separately, audited with a reason, and never
fabricate exam scores or quest completion. See [docs/ACCOUNTS.md](docs/ACCOUNTS.md).

## Layout

```
src/skillvoyage/
  config.py          settings and constants (the only place that reads env vars)
  orchestrator.py    LearningPlatform: sessions, reviews and re-planning
  tuning.py          per-agent settings loaded from agents.toml
  safety.py          untrusted-input wrapper
  agents/            agent loop, tools, Coach Planner, specialists, learning coach
  services/          scoring, exams, ranking, roadmap, sessions, bookings, intake, journey,
                     assistant, local knowledge, season demand, scenarios
  domain/            plain data types (sessions, bookings, intake, models)
  storage/           SQLite schema and repositories (the only place with SQL), demo seed
  llm/               provider-neutral client, OpenAI-compatible adapter, fallback router,
                     offline stub model
  audio/             speech-to-text and text-to-speech for learning sessions
  web/api.py         the HTTP API used by both websites
  web/app.py         older Streamlit screens (offline prototype)
  cli/               command-line tools (see below)
  data/              quests, scenarios, seed guides, local knowledge, calibration answers
frontend/            worker site (React, Vite, TypeScript)
tourist-web/        tourist booking site (React, Vite, TypeScript)
tests/               automated tests
docs/CODING_STANDARDS.md
agents.toml          per-agent tuning
```

## Command-line tools

Run these from the project folder with `$env:PYTHONPATH = "src"` set first.

```powershell
# Watch the agents work through a whole journey, with scripted decisions (no key needed)
.\.venv\Scripts\python.exe -m skillvoyage.cli.demo

# A real journey with the live model: interview, placement check, then one quest
.\.venv\Scripts\python.exe -m skillvoyage.cli.live_journey

# Check each configured model for chat, tool calling and JSON output
.\.venv\Scripts\python.exe -m skillvoyage.cli.spike check-llm

# Score the speech coach on answers of known quality (see data/calibration.json)
.\.venv\Scripts\python.exe -m skillvoyage.cli.calibrate
```

## Tests and checks

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m mypy
```

For the websites, run `npm run build` in `frontend/` and in `tourist-web/`. Each one type-checks
and builds.

## Tune the agents

Edit `agents.toml`: each agent's `temperature`, `max_steps` and `extra_instructions`. No code
changes are needed. Typos in key names are rejected at start-up. Measure a change with
`skillvoyage.cli.calibrate` before you trust it.

Hosted models can be steered (prompts, temperature, model choice) but not retrained. Retraining
would need an open model, for example from Hugging Face.

## Status

**Working:** the agent loop, the session rules, roadmap and placement, quests with coaching and
voice input/output, exams with badges (tested offline), ranking, the booking flow, the assistant
with local knowledge, both websites, and a live Gemini run of interview, placement and quest.

**Not finished:**
- The coach is still too lenient on grammar errors in the calibration set.
- The exam has not yet been run end to end with a live model.
- Sinhala and Tamil output has not been checked by a native speaker.
- Account email verification and password recovery are not built yet; booking requests are not
  translated for guides.
- The local routes are unverified drafts until a local guide checks them.
- The tourist site's name ("Trust Guide") should be checked as a trademark before launch.
