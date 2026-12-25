"""Create the first administrator interactively; never accepts passwords on the command line."""
import argparse
import getpass
import re

from sqlalchemy import select

from .db import Session
from .models import School, User
from .security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision the first School Inventory administrator.")
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--school-id", type=int, required=True)
    args = parser.parse_args()

    full_name = args.full_name.strip()
    email = args.email.strip().lower()
    if not full_name or len(full_name) > 150 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        parser.error("Provide a full name and a valid email.")
    password = getpass.getpass("Administrator password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 12 or len(password) > 128:
        parser.error("Password must be between 12 and 128 characters.")
    if password != confirmation:
        parser.error("Passwords do not match.")

    with Session.begin() as db:
        if not db.get(School, args.school_id):
            parser.error("The selected school does not exist.")
        if db.scalar(select(User.id).where(User.role == "Administrator").limit(1)):
            parser.error("An administrator already exists; use the authenticated user-management API.")
        if db.scalar(select(User.id).where(User.email == email)):
            parser.error("That email is already in use.")
        db.add(User(
            school_id=args.school_id,
            username=full_name,
            email=email,
            password_hash=hash_password(password),
            role="Administrator",
            department_id=None,
        ))
    print(f"Created the initial administrator account for {full_name}.")


if __name__ == "__main__":
    main()
