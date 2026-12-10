"""Seed demo accounts (admin / agent / researcher).

Run inside the backend container:
    python -m app.seed
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models.auth import RoleEnum, User
from app.services.auth_service import create_user

DEMO_USERS = [
    ("admin@forest.local", "Admin2026!", "Administrateur", RoleEnum.ADMIN),
    ("agent@forest.local", "Agent2026!", "Agent terrain", RoleEnum.AGENT),
    ("researcher@forest.local", "Chercheur2026!", "Chercheur", RoleEnum.RESEARCHER),
]


def seed():
    app = create_app()
    with app.app_context():
        db.create_all()
        for email, password, name, role in DEMO_USERS:
            if User.query.filter_by(email=email).first() is None:
                create_user(email, password, name, role)
                print(f"created {email} ({role.value})")
            else:
                print(f"exists  {email}")
        print("seed done")


if __name__ == "__main__":
    seed()
