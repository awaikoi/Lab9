import re

import models
from routes.auth import LOGIN_ATTEMPTS


def get_csrf(client, path):
    response = client.get(path)
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    return match.group(1).decode() if match else ''


def test_security_headers_are_added_to_html_and_api(guest_client):
    html = guest_client.get("/")
    assert html.headers["X-Content-Type-Options"] == "nosniff"
    assert html.headers["X-Frame-Options"] == "DENY"
    assert "strict-origin" in html.headers["Referrer-Policy"]

    api = guest_client.get("/api/v1/products")
    assert api.headers["X-Content-Type-Options"] == "nosniff"


def test_api_mutation_rejects_external_origin(client):
    response = client.post(
        "/api/v1/categories",
        json={"name": "Новина"},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert "Джерело" in response.get_json()["error"]["message"]


def test_control_characters_are_rejected_in_json(client):
    response = client.post(
        "/api/v1/products",
        json={"name": "Товар\x00заборонений", "price": 10},
    )

    assert response.status_code == 400
    assert "name" in response.get_json()["error"]["details"]


def test_login_lockout_after_five_failed_attempts(app, guest_client):
    LOGIN_ATTEMPTS.clear()
    for _ in range(5):
        page = guest_client.get("/login")
        csrf = get_csrf(guest_client, "/login")
        guest_client.post(
            "/login",
            data={
                "csrf_token": csrf,
                "email": "locked@example.com",
                "password": "wrong-password",
            },
        )

    page = guest_client.get("/login")
    response = guest_client.post(
        "/login",
        data={
            "csrf_token": get_csrf(guest_client, "/login"),
            "email": "locked@example.com",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 429
    LOGIN_ATTEMPTS.clear()


def test_database_indexes_exist(app):
    with app.app_context():
        models.close_db()
        db = models.get_db()
        index_names = {
            row["name"]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }

    assert "idx_products_active_category" in index_names
