"""Create an administrator interactively; never expose public admin signup or default passwords."""

import getpass

from skillvoyage.config import Settings
from skillvoyage.errors import ValidationError
from skillvoyage.services.accounts import AccountService
from skillvoyage.storage.accounts import AccountRepository
from skillvoyage.storage.database import Database


def main() -> None:
    """Bootstrap an administrator in the same configured database as the API."""
    settings = Settings.from_env()
    db = Database(settings.db_path)
    try:
        email = input("Admin email: ").strip()
        name = input("Admin name: ").strip()
        password = getpass.getpass("Password (10+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            raise ValidationError("Passwords do not match.")
        user = AccountService(AccountRepository(db)).register(email, name, password, "admin")
        print(f"Administrator created: {user.email}. Sign in on the tourist site's login page.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
