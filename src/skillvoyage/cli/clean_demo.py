"""Remove original synthetic seed data, keeping a recoverable SQLite backup first."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from skillvoyage.config import Settings
from skillvoyage.storage.database import Database
from skillvoyage.storage.seed import remove_demo_data


def main() -> None:
    """Back up the configured database and clean only identified synthetic workers."""
    settings = Settings.from_env()
    source = Path(settings.db_path).resolve()
    if not source.is_file():
        print("No existing database to clean. New databases start empty.")
        return
    destination = Path(".venv/backups")
    destination.mkdir(parents=True, exist_ok=True)
    backup = (
        destination / f"{source.stem}-before-demo-cleanup-{datetime.now(UTC):%Y%m%dT%H%M%S%f}.db"
    )
    with sqlite3.connect(source) as original, sqlite3.connect(backup) as copy:
        original.backup(copy)
    db = Database(str(source))
    try:
        count = remove_demo_data(db)
        print(f"Removed {count} synthetic worker profiles and their demo activity.")
        print(f"Registered accounts and their data were retained. Backup: {backup.resolve()}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
