"""Load synthetic demo workers into an empty database."""

import json
from datetime import date, timedelta
from importlib import resources
from typing import Any

from skillvoyage.config import BADGE_VALIDITY_DAYS
from skillvoyage.domain.models import JobType, SpeakingLevel, SupportLanguage, TargetLanguage
from skillvoyage.storage.repositories import Repositories


def _load_seed() -> list[dict[str, Any]]:
    text = resources.files("skillvoyage").joinpath("data/seed_workers.json").read_text("utf-8")
    return list(json.loads(text)["workers"])


def seed_demo_data(repos: Repositories, today: date) -> list[int]:
    """Insert the synthetic workers and return their ids in file order.

    This is the only place besides ``ExamService`` that writes badges, and only for fake data.
    """
    ids: list[int] = []
    for entry in _load_seed():
        worker = repos.workers.add(
            name=entry["name"],
            job=JobType(entry["job"]),
            town=entry["town"],
            support_language=SupportLanguage(entry["support_language"]),
            strengths=entry["strengths"],
        )
        ids.append(worker.id)
        for progress in entry["progress"]:
            language = TargetLanguage(progress["language"])
            if "placement" in progress:
                repos.progress.set_placement(
                    worker.id, language, SpeakingLevel(progress["placement"])
                )
            if "verified" in progress:
                repos.progress.raise_verified(
                    worker.id, language, SpeakingLevel(progress["verified"])
                )
            if progress.get("quests"):
                repos.progress.add_completed_quests(worker.id, language, progress["quests"])
        if "badge" in entry:
            badge = entry["badge"]
            issued = today - timedelta(days=badge["days_ago"])
            repos.badges.issue(
                worker.id,
                TargetLanguage(badge["language"]),
                SpeakingLevel(badge["level"]),
                badge["score"],
                issued,
                issued + timedelta(days=BADGE_VALIDITY_DAYS),
            )
        for rating in entry.get("reviews", []):
            repos.reviews.add(worker.id, rating, "", today)
        bookings = entry.get("bookings")
        if bookings:
            for index in range(bookings["total"]):
                repos.bookings.add(
                    worker.id, "completed", responded_on_time=index < bookings["on_time"]
                )
    return ids
