"""Reset a user's password securely for local administration."""
import argparse
import getpass
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from .db import Session
from .models import User
from .security import hash_password


def reset_user_password(db: DbSession, identity: str, password: str) -> str:
    normalized = identity.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == normalized))
    if user is None:
        raise LookupError("User not found")

    user.password_hash = hash_password(password)
    return user.username


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset a School Inventory user's password.")
    parser.add_argument("--identity", required=True, help="The user's email address")
    args = parser.parse_args()

    password = getpass.getpass("New password (12-128 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if not 12 <= len(password) <= 128:
        parser.error("Password must be between 12 and 128 characters.")
    if password != confirmation:
        parser.error("Passwords do not match.")

    try:
        with Session.begin() as db:
            username = reset_user_password(db, args.identity, password)
    except LookupError as error:
        parser.error(str(error))

    print(f"Password reset for {username}.")


if __name__ == "__main__":
    main()
