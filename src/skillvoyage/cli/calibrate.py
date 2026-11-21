r"""Measure the speech coach against answers of known quality.

Each case is a German answer to a tourist's question. The coach should give it a score inside the
band it belongs to. Run with the live model (keys in .env):

    $env:PYTHONPATH = "src"
    .\.venv\Scripts\python.exe -m skillvoyage.cli.calibrate
"""

import io
import json
import sys
from dataclasses import dataclass
from datetime import date
from importlib import resources
from typing import Any

from skillvoyage.agents import AppContext, build_specialist
from skillvoyage.config import Settings
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import SkillVoyageError
from skillvoyage.llm import LLMClient
from skillvoyage.llm.factory import build_llm
from skillvoyage.storage import Database
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.tuning import Tuning

WORKER_ID = 1
CLOCK_DAY = date(2026, 11, 22)


@dataclass(frozen=True, slots=True)
class CaseResult:
    """How the coach scored one answer compared with the band it belongs to."""

    case_id: str
    band: str
    average: float | None
    within: bool
    detail: str


def load_calibration() -> dict[str, Any]:
    """Read the bundled calibration set."""
    text = resources.files("skillvoyage").joinpath("data/calibration.json").read_text("utf-8")
    return dict(json.loads(text))


def _in_band(average: float, band: str, bands: dict[str, list[float]]) -> bool:
    low, high = bands[band]
    return low <= average <= high


def score_case(llm: LLMClient, case: dict[str, Any], bands: dict[str, list[float]]) -> CaseResult:
    """Ask the real speech coach to judge one answer inside a fresh quest session."""
    ctx = AppContext.create(
        llm,
        Database(":memory:"),
        clock=lambda: CLOCK_DAY,
        tuning=Tuning.load(Settings.from_env().tuning_path),
    )
    seed_demo_data(ctx.repos, CLOCK_DAY)
    language = TargetLanguage.GERMAN
    ctx.roadmap.build(WORKER_ID, language, SpeakingLevel.HELPER, "calibration", "calibration")
    session = ctx.sessions.start_quest(WORKER_ID, language)
    opening = (
        ctx.scenarios.get(session.scenario_id).tourist_opening
        if session.scenario_id
        else ("Entschuldigung, wie komme ich zum Zahntempel?")
    )
    ctx.sessions.add_agent_turn(session.id, opening)
    ctx.sessions.add_worker_turn(session.id, case["answer"])

    build_specialist("speech_coach", ctx).run(
        f"Assess the worker's latest answer in quest session {session.id}. Call get_session, "
        "then call assess_turn once.",
        untrusted={"worker_answer": case["answer"]},
        run_id=f"calibration-{case['id']}",
    )
    assessed = [t for t in ctx.sessions.turns(session.id) if t.assessment is not None]
    if not assessed:
        return CaseResult(case["id"], case["band"], None, False, "coach did not assess")
    a = assessed[-1].assessment
    assert a is not None
    average = round(a.average, 2)
    ratings = (
        f"understandable {a.understandable:.2f}, correct {a.correct:.2f}, polite {a.polite:.2f}"
    )
    return CaseResult(
        case["id"],
        case["band"],
        average,
        _in_band(average, case["band"], bands),
        ratings,
    )


def main() -> int:
    """Score every case and print a table with the agreement rate."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings.from_env()
    if not settings.providers:
        print("No provider key in .env.")
        return 2
    llm = build_llm(settings)
    calibration = load_calibration()
    bands: dict[str, list[float]] = calibration["bands"]
    results: list[CaseResult] = []
    for case in calibration["cases"]:
        try:
            result = score_case(llm, case, bands)
        except SkillVoyageError as exc:
            result = CaseResult(case["id"], case["band"], None, False, f"error: {exc}")
        results.append(result)
        mark = "OK  " if result.within else "MISS"
        score = "n/a" if result.average is None else f"{result.average:.2f}"
        print(
            f"{mark} {result.case_id:<24} expected {result.band:<9} got {score:<5} {result.detail}"
        )
    agreed = sum(r.within for r in results)
    print(f"\nWithin the expected band: {agreed} of {len(results)}")
    return 0 if agreed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
