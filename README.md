# SkillVoyage AI

Agentic platform that takes a local tourism worker from their real language level to a verified
spoken skill and onto a tourist booking site. Competition build for INNOHACK 26 (Team Alpha).
Full plan: [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md). Rules for contributors:
[docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md).

## What exists today: the agentic platform

One supervisor and four specialists share one memory (SQLite). Every agent is the same small loop
(`agents/base.py`): the model picks a tool, the code runs it, the result goes back to the model.
`orchestrator.LearningPlatform` is the single entry point a screen calls.

```
 worker  --answer-->  LearningPlatform  --runs-->  agents  --tools-->  session engine + shared memory
                                          |
   interview / placement  -> Skill Profiler   (adaptive questions, real level)
   quest                  -> Speaking Partner (AI tourist, difficulty follows answers)
                             Speech Coach     (per-answer feedback in Sinhala/Tamil + pronunciation)
   exam                   -> Speaking Partner (fresh situation, no hints) + Speech Coach (rubric)
   after EVERY session and review -> Coach Planner (reads memory, edits the roadmap, picks next step)
```

The Coach Planner can: build a roadmap from the placed level, insert a focused quest after a weak
review, skip mastered quests, check exam readiness and choose the language by season.

Rules are plain code, not prompts, so no model can bend them: turn order, the 45-second exam
answer limit, difficulty moves one step at a time, exam eligibility (all quests done, level not
already verified, one exam at a time, retake cooldown), a pass mark of 75, badges only from
`ExamService.grade_session` on an ended exam, ranking weights 40/30/15/15, 12-month badge expiry.
Worker speech is only ever passed to agents as untrusted data.

## Layout

```
src/skillvoyage/
  config.py        settings + constants (only place that reads env vars)
  errors.py        project exceptions
  safety.py        prompt-injection guard
  domain/          pure data types
  storage/         SQLite schema, repositories (the only SQL), demo seed
  services/        scoring, exams, ranking, season demand, scenarios, quest catalogue,
                   roadmap, session engine
  llm/             provider-neutral client, OpenAI-compatible adapter, fallback router, scripted model
  audio/           speech-to-text (Gemini chat audio, Whisper), gTTS text-to-speech with cache
  tuning.py        per-agent settings loaded from agents.toml
  agents/          agent loop, tools, planner, 4 specialists, registry, session tools
  orchestrator.py  LearningPlatform: start/answer sessions, reviews, re-planning
  cli/             demo
  data/            scenarios.json, seed_workers.json (synthetic)
tests/             offline tests (no API key needed)
docs/              plan and standards
```

## Run it (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install openai python-dotenv gTTS pytest ruff mypy
$env:PYTHONPATH = "src"

# Watch the agents work, offline (scripted decisions, real tools and rules):
.\.venv\Scripts\python.exe -m skillvoyage.cli.demo

# Same scenes with a real model: copy .env.example to .env, add a key, then:
.\.venv\Scripts\python.exe -m skillvoyage.cli.demo --live

# Quality gates:
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m mypy
```

## Try your API keys (Phase 0 spike)

Copy `.env.example` to `.env` and add at least one key (Gemini recommended; Groq adds Whisper).

```powershell
$env:PYTHONPATH = "src"
# Does each provider chat, call tools and return JSON? (compared side by side)
.\.venv\Scripts\python.exe -m skillvoyage.cli.spike check-llm
# Which provider hears your German/Russian/Chinese/Tamil/Sinhala best? Record a short .wav first.
.\.venv\Scripts\python.exe -m skillvoyage.cli.spike stt sample_si.wav --lang si
# Hear the tourist's voice (saved to cache/spike/)
.\.venv\Scripts\python.exe -m skillvoyage.cli.spike tts "Guten Tag!" --lang de
# The full agent scenes with the real model
.\.venv\Scripts\python.exe -m skillvoyage.cli.demo --live
```

## Run the screens (no API key needed)

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m streamlit run src/skillvoyage/web/app.py
```

The screens use an offline stub model, so every flow works without internet. Its replies are
canned, so the words are not meaningful; it proves the wiring. Add keys to `.env` and tick
"Use live model" in the sidebar to use a real model. The demo data resets when that setting changes.

The Worker screen runs the interview, placement check, quest and exam, and shows the roadmap and
badges. The Tourist screen searches verified workers and takes a review. Styling is not done yet.

## Tune the agents

Edit [agents.toml](agents.toml): per-agent `temperature`, `max_steps` and `extra_instructions`,
no code changes. Typos in key names are rejected at start-up. Providers and models are chosen in
`.env` (`LLM_PROVIDER_ORDER`, `*_MODEL`, `*_STT_MODEL`).

Hosted APIs can be steered (prompts, temperature, model choice) but not retrained. To retrain,
use open models from Hugging Face; see "Hugging Face" in the plan.

## Not built yet

The Streamlit worker app and tourist site, real recordings and speech in the loop (the audio
modules exist and are tested, but are not yet connected to sessions), the booking flow, and live
API tuning. Booking is deliberately minimal: the agentic platform comes first. See the plan.
