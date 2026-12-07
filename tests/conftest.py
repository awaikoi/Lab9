import os
import tempfile
from pathlib import Path

_TEST_DB_DIR = tempfile.TemporaryDirectory(prefix="lab7-tests-")

os.environ["DATABASE"] = str(
    Path(_TEST_DB_DIR.name) / "test.sqlite"
)

import pytest
import models
from app import app as flask_app


@pytest.fixture
def app():
    flask_app.config.update(
        TESTING=True,
        ADMIN_EMAIL="admin@example.com",
        ADMIN_PASSWORD="test-admin-password-123",
    )

    db_path = Path(flask_app.config["DATABASE"])

    db_path.unlink(missing_ok=True)

    with flask_app.app_context():
        models.init_db()

    yield flask_app

    with flask_app.app_context():
        models.close_db()


@pytest.fixture
def admin_client(app):
    return make_logged_in_admin_client(app)


@pytest.fixture
def client(admin_client):
    # Existing API workflow tests exercise administrator-only mutations.
    return admin_client


@pytest.fixture
def guest_client(app):
    return app.test_client()


def make_logged_in_admin_client(app):
    client = app.test_client()
    with app.app_context():
        admin = models.get_user_by_email("admin@example.com")
    with client.session_transaction() as session:
        session["user_id"] = admin["id"]
    return client
