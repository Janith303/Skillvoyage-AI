"""Load synthetic demo workers into an empty database."""

import json
from datetime import date, timedelta
from importlib import resources
from typing import Any

from skillvoyage.config import BADGE_VALIDITY_DAYS
from skillvoyage.domain.models import JobType, SpeakingLevel, SupportLanguage, TargetLanguage
from skillvoyage.storage.database import Database
from skillvoyage.storage.repositories import Repositories


def _load_seed() -> list[dict[str, Any]]:
    text = resources.files("skillvoyage").joinpath("data/seed_workers.json").read_text("utf-8")
    return list(json.loads(text)["workers"])


def seed_demo_data(repos: Repositories, today: date) -> list[int]:
    """Insert the synthetic workers and return their ids in file order.

    This loader writes only synthetic demo badges; real grants use exam or admin services.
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


def remove_demo_data(db: Database) -> int:
    """Remove known synthetic seed workers, retaining all registered guides and real data.

    Match every original profile field, and skip any worker linked to an account or intake.
    The API never invokes this operation automatically.
    """
    ids = []
    for entry in _load_seed():
        for row in db.query_all(
            "SELECT * FROM workers WHERE name = ? AND job = ? AND town = ? "
            "AND support_language = ? AND NOT EXISTS "
            "(SELECT 1 FROM accounts a WHERE a.worker_id = workers.id) "
            "AND NOT EXISTS (SELECT 1 FROM worker_intakes i "
            "WHERE json_extract(i.state, '$.worker_id') = workers.id) "
            "AND NOT EXISTS (SELECT 1 FROM booking_requests b "
            "WHERE b.worker_id = workers.id AND b.tourist_account_id IS NOT NULL)",
            (entry["name"], entry["job"], entry["town"], entry["support_language"]),
        ):
            if json.loads(row["strengths"]) == entry["strengths"]:
                ids.append(row["id"])
    with db.transaction() as conn:
        for worker_id in ids:
            conn.execute(
                "DELETE FROM turns WHERE session_id IN "
                "(SELECT id FROM sessions WHERE worker_id = ?)",
                (worker_id,),
            )
            # Delete children before their referenced worker/booking/roadmap rows.
            for table in (
                "reviews",
                "booking_requests",
                "sessions",
                "roadmap_items",
                "badges",
                "guide_admin_events",
                "guide_verification_events",
                "language_progress",
                "weak_areas",
                "next_steps",
                "bookings",
                "workers",
            ):
                column = "id" if table == "workers" else "worker_id"
                conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (worker_id,))
    return len(ids)
