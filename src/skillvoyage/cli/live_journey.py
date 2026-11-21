r"""Run a real journey against the live model: interview, placement check, then one quest.

The worker's answers are typed below. The tourist, the coach and the planner are all live model
calls, so this shows what the agents really do. It stops at the first error and says what it was.

    $env:PYTHONPATH = "src"
    $env:GEMINI_MODEL = "gemini-3.5-flash-lite"   # optional: override the model for this run
    .\\.venv\\Scripts\\python.exe -m skillvoyage.cli.live_journey
"""

import io
import sys
from collections.abc import Callable

from skillvoyage.config import Settings
from skillvoyage.domain.learning import SessionStatus
from skillvoyage.domain.models import TargetLanguage
from skillvoyage.errors import SkillVoyageError
from skillvoyage.orchestrator import TurnOutcome
from skillvoyage.web.state import build_state, live_available

WORKER_ID = 1
GERMAN = TargetLanguage.GERMAN
ANSWERS: dict[str, tuple[str, ...]] = {
    "interview": (
        "Ich fahre seit zehn Jahren Tuk-Tuk in Kandy.",
        "Meistens Touristen aus Deutschland im Winter. Ich möchte Reiseführer werden.",
    ),
    "placement": (
        "Guten Tag! Ich komme aus Kandy und fahre seit zehn Jahren Tuk-Tuk.",
        "Gehen Sie geradeaus, dann links an der Ampel. Der Bahnhof ist fünf Minuten weit.",
        "Ein Ticket kostet dreihundert Rupien. Ich rufe Ihnen sofort ein Tuk-Tuk.",
    ),
    "quest": (
        "Der Tempel ist zehn Minuten mit dem Tuk-Tuk. Ich fahre Sie gern.",
        "Vierhundert Rupien ist ein fairer Preis. Bitte steigen Sie ein.",
        "Gern! Wir fahren gleich los. Haben Sie noch einen Wunsch?",
    ),
}


def _show(label: str, outcome: TurnOutcome) -> None:
    print(f"  [{label}] status={outcome.status.value}")
    if outcome.agent_text:
        print(f"    agent: {outcome.agent_text}")
    if outcome.feedback:
        f = outcome.feedback
        print(
            f"    coach: understandable {f.understandable:.2f}, correct {f.correct:.2f}, "
            f"polite {f.polite:.2f} - {f.feedback}"
        )
        for mistake in f.mistakes:
            print(f"      fix: '{mistake.wrong}' -> '{mistake.correct}' ({mistake.explanation})")
    if outcome.result:
        print(f"    result: {outcome.result}")
    if outcome.plan_summary:
        print(f"    planner: {outcome.plan_summary}")


def _run(
    kind: str,
    opening: TurnOutcome,
    answers: tuple[str, ...],
    platform_reply: Callable[[int, str], TurnOutcome],
) -> TurnOutcome:
    print(f"\n== {kind} ==")
    _show("open", opening)
    outcome = opening
    for text in answers:
        if outcome.status is SessionStatus.FINALIZED:
            break
        print(f"  worker: {text}")
        outcome = platform_reply(outcome.session_id, text)
        _show("answer", outcome)
    if outcome.status is not SessionStatus.FINALIZED:
        print("  (scripted answers used up; the session is still open)")
    return outcome


def main() -> int:
    """Run the three sessions and report the first failure, if any."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if not live_available():
        print("No provider key found in .env. Add GEMINI_API_KEY first.")
        return 2
    settings = Settings.from_env()
    provider = settings.providers[0]
    print(f"Live model: {provider.name} / {provider.model}")

    state = build_state(use_live=True)
    platform = state.platform
    try:
        opening = platform.start_interview(WORKER_ID)
        _run("interview", opening, ANSWERS["interview"], platform.reply)

        opening = platform.start_placement(WORKER_ID, GERMAN)
        _run("placement", opening, ANSWERS["placement"], platform.reply)
        roadmap = state.ctx.roadmap.summary(WORKER_ID, GERMAN)
        print(f"\nRoadmap after placement: {len(roadmap)} quests")

        opening = platform.start_quest(WORKER_ID, GERMAN)
        _run("quest", opening, ANSWERS["quest"], platform.reply)
    except SkillVoyageError as exc:
        print(f"\nStopped: {type(exc).__name__}: {exc}")
        return 1
    print("\nLive journey finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
