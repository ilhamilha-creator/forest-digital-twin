import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    app = create_app(
        "development",
        settings={
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": os.environ.get(
                "TEST_DATABASE_URL", "sqlite:///:memory:"
            ),
            "RATELIMIT_ENABLED": False,
        },
    )
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
