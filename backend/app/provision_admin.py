"""Create the first administrator interactively; never accepts passwords on the command line."""
import argparse
import getpass

from sqlalchemy import select

from .db import Session
from .models import User
from .security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision the first School Inventory administrator.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    username = args.username.strip().lower()
    email = args.email.strip().lower()
    if len(username) < 3 or len(username) > 64 or "@" not in email:
        parser.error("Provide a 3-64 character username and a valid email.")
    password = getpass.getpass("Administrator password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 12 or len(password) > 128:
        parser.error("Password must be between 12 and 128 characters.")
    if password != confirmation:
        parser.error("Passwords do not match.")

    with Session.begin() as db:
        if db.scalar(select(User.id).where(User.role == "Administrator").limit(1)):
            parser.error("An administrator already exists; use the authenticated user-management API.")
        if db.scalar(select(User.id).where((User.username == username) | (User.email == email))):
            parser.error("That username or email is already in use.")
        db.add(User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="Administrator",
            department_id=None,
            is_active=True,
        ))
    print(f"Created the initial administrator account for {username}.")


if __name__ == "__main__":
    main()
