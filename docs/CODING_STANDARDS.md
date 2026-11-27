# Coding standards

These are enforced by tooling, not by good intentions. Run all three before every commit:

```powershell
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
```

## Rules

1. **Type everything.** Full annotations on every function; `mypy --strict` must pass.
2. **Document public code.** Module, class and public function docstrings in Google style (one summary line, then detail only when it helps).
3. **Dependencies point inward.**
   `domain` (pure data) <- `services` / `storage` <- `llm` <- `agents` <- `cli` / apps.
   `domain` imports nothing from the project; agents never touch SQL; repositories never call an LLM.
4. **No SQL outside `storage/`.** Agents read and write shared memory only through repositories.
5. **Business rules live in services, not prompts.** The pass mark (75), ranking weights (40/30/15/15) and badge rules are code. The LLM supplies judgement (rubric inputs, wording); code computes totals and decisions.
6. **Exam badges are issued by `ExamService.grade`.** The explicitly authorized admin exception is
   `GuideAdministration.adjust`: only an authenticated, active admin may grant, set or revoke a
   language level. These changes are audited and labelled `source=admin`, with no fabricated exam
   score. Agents cannot access this path. `storage/seed.py` may still load synthetic demo badges.
7. **Untrusted text is data.** Anything typed or spoken by a user or tourist is passed through `safety.wrap_untrusted` and never concatenated into a system prompt.
8. **Secrets only in `.env`.** Settings are read in `config.py` and nowhere else.
9. **Inject dependencies** (LLM client, database, clock). No hidden globals, so tests can use `ScriptedLLM`, an in-memory database and a fixed date.
10. **Fail loudly and specifically.** Raise the exceptions in `skillvoyage.errors`; do not catch bare `Exception`.
11. **Tests with every feature.** Business rules and agent behaviour are covered by tests that run offline with no API key.
12. **Small, named constants** instead of magic numbers; names say what, comments say why.
13. **Only synthetic or consented data** in the repo, tests and demos.
