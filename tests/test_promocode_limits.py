import sqlite3

import pytest

import models

EXHAUSTED = "Ліміт використань цього промокоду вичерпано."
PER_EMAIL = "Ви вже використали цей промокод"


def make_product(client, price=100, stock=100):
    response = client.post(
        "/api/v1/products", json={"name": "Тестовий товар", "price": price, "stock": stock}
    )
    assert response.status_code == 201
    return response.get_json()["id"]


def make_promo(client, code="SALE10", **extra):
    response = client.post(
        "/api/v1/promocodes",
        json={"code": code, "discount_percent": 10, **extra},
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def make_order(client, product_id, promo="SALE10", email="buyer@example.com"):
    return client.post(
        "/api/v1/orders",
        json={
            "email": email,
            "address": "м. Луцьк",
            "promo_code": promo,
            "items": [{"product_id": product_id, "quantity": 1}],
        },
    )


def promo_row(client, code="SALE10"):
    return next(p for p in client.get("/api/v1/promocodes").get_json() if p["code"] == code)


# ----------------------------------------------------------- створення / API

def test_promo_without_limits_is_unlimited(client):
    product_id = make_product(client)
    promo = make_promo(client)

    assert promo["max_uses"] is None
    assert promo["max_uses_per_email"] is None
    assert promo["used_count"] == 0
    assert promo["uses_left"] is None

    for index in range(5):
        assert make_order(client, product_id, email=f"u{index}@example.com").status_code == 201


def test_create_promo_with_limits(client):
    promo = make_promo(client, max_uses=3, max_uses_per_email=1)

    assert promo["max_uses"] == 3
    assert promo["max_uses_per_email"] == 1
    assert promo["uses_left"] == 3


@pytest.mark.parametrize("field", ["max_uses", "max_uses_per_email"])
@pytest.mark.parametrize("value", [0, -1, 1.5, "5", True])
def test_invalid_limit_returns_400(client, field, value):
    response = client.post(
        "/api/v1/promocodes",
        json={"code": "BAD", "discount_percent": 10, field: value},
    )

    assert response.status_code == 400
    assert field in response.get_json()["error"]["details"]


def test_null_limit_means_no_limit(client):
    promo = make_promo(client, max_uses=None, max_uses_per_email=None)

    assert promo["max_uses"] is None


# ------------------------------------------------------- загальний ліміт

def test_total_limit_blocks_extra_orders(client):
    product_id = make_product(client)
    make_promo(client, max_uses=2)

    assert make_order(client, product_id, email="a@example.com").status_code == 201
    assert make_order(client, product_id, email="b@example.com").status_code == 201
    response = make_order(client, product_id, email="c@example.com")

    assert response.status_code == 400
    assert response.get_json()["error"]["message"] == EXHAUSTED


def test_used_count_and_uses_left_grow_with_orders(client):
    product_id = make_product(client)
    make_promo(client, max_uses=3)

    make_order(client, product_id)
    make_order(client, product_id)

    row = promo_row(client)
    assert row["used_count"] == 2
    assert row["uses_left"] == 1


def test_one_time_promo(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)

    assert make_order(client, product_id, email="a@example.com").status_code == 201
    assert make_order(client, product_id, email="b@example.com").status_code == 400
    assert promo_row(client)["uses_left"] == 0


def test_rejected_order_does_not_consume_a_use(client):
    product_id = make_product(client, stock=1)
    make_promo(client, max_uses=1)

    # другий товар не вистачає на складі → замовлення відхилено цілком
    response = client.post(
        "/api/v1/orders",
        json={
            "email": "a@example.com",
            "address": "м. Луцьк",
            "promo_code": "SALE10",
            "items": [{"product_id": product_id, "quantity": 5}],
        },
    )

    assert response.status_code == 400
    assert promo_row(client)["used_count"] == 0
    assert make_order(client, product_id).status_code == 201


def test_cancelled_order_frees_a_use(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)
    order_id = make_order(client, product_id).get_json()["id"]
    assert make_order(client, product_id, email="x@example.com").status_code == 400

    client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "Скасовано"})

    assert promo_row(client)["used_count"] == 0
    assert make_order(client, product_id, email="x@example.com").status_code == 201


def test_deleted_order_frees_a_use(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)
    order_id = make_order(client, product_id).get_json()["id"]

    client.delete(f"/api/v1/orders/{order_id}")

    assert make_order(client, product_id).status_code == 201


def test_limit_applies_case_insensitively_to_code(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)

    assert make_order(client, product_id, promo="sale10").status_code == 201
    assert make_order(client, product_id, promo="SALE10", email="z@example.com").status_code == 400


def test_orders_without_promo_do_not_count(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)

    plain = client.post(
        "/api/v1/orders",
        json={"email": "a@example.com", "address": "м. Луцьк",
              "items": [{"product_id": product_id, "quantity": 1}]},
    )

    assert plain.status_code == 201
    assert promo_row(client)["used_count"] == 0


def test_limits_are_counted_per_promo(client):
    product_id = make_product(client)
    make_promo(client, "ONE", max_uses=1)
    make_promo(client, "TWO", max_uses=1)

    assert make_order(client, product_id, promo="ONE").status_code == 201
    assert make_order(client, product_id, promo="TWO").status_code == 201


# ------------------------------------------------------- ліміт на email

def test_per_email_limit_blocks_same_email(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=1)

    assert make_order(client, product_id, email="a@example.com").status_code == 201
    response = make_order(client, product_id, email="a@example.com")

    assert response.status_code == 400
    assert PER_EMAIL in response.get_json()["error"]["message"]


def test_per_email_limit_allows_other_emails(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=1)

    assert make_order(client, product_id, email="a@example.com").status_code == 201
    assert make_order(client, product_id, email="b@example.com").status_code == 201


def test_per_email_limit_ignores_email_case_and_spaces(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=1)

    assert make_order(client, product_id, email="Buyer@Example.com").status_code == 201
    assert make_order(client, product_id, email="buyer@example.com").status_code == 400


def test_per_email_limit_of_two(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=2)

    assert make_order(client, product_id).status_code == 201
    assert make_order(client, product_id).status_code == 201
    assert make_order(client, product_id).status_code == 400


def test_cancelled_order_frees_per_email_use(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=1)
    order_id = make_order(client, product_id).get_json()["id"]

    client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "Скасовано"})

    assert make_order(client, product_id).status_code == 201


def test_both_limits_work_together(client):
    product_id = make_product(client)
    make_promo(client, max_uses=2, max_uses_per_email=1)

    assert make_order(client, product_id, email="a@example.com").status_code == 201
    assert make_order(client, product_id, email="a@example.com").status_code == 400  # email
    assert make_order(client, product_id, email="b@example.com").status_code == 201
    response = make_order(client, product_id, email="c@example.com")  # загальний
    assert response.get_json()["error"]["message"] == EXHAUSTED


# ------------------------------------------------------- перевірка в кошику

def test_validate_endpoint_reports_exhausted_limit(client):
    product_id = make_product(client)
    make_promo(client, max_uses=1)
    make_order(client, product_id)

    body = client.get("/api/v1/promocodes/SALE10/validate?subtotal=100").get_json()

    assert body == {"valid": False, "reason": EXHAUSTED}


def test_validate_endpoint_checks_email_when_given(client):
    product_id = make_product(client)
    make_promo(client, max_uses_per_email=1)
    make_order(client, product_id, email="a@example.com")

    used = client.get(
        "/api/v1/promocodes/SALE10/validate?subtotal=100&email=a@example.com"
    ).get_json()
    other = client.get(
        "/api/v1/promocodes/SALE10/validate?subtotal=100&email=b@example.com"
    ).get_json()
    anonymous = client.get("/api/v1/promocodes/SALE10/validate?subtotal=100").get_json()

    assert used["valid"] is False and PER_EMAIL in used["reason"]
    assert other["valid"] is True
    assert anonymous["valid"] is True  # без email ліміт на покупця не перевіряється


# ----------------------------------------------------------------- моделі

def test_add_promocode_rejects_bad_limit(app):
    with app.app_context():
        with pytest.raises(ValueError):
            models.add_promocode("X", discount_percent=5, max_uses=0)
        with pytest.raises(ValueError):
            models.add_promocode("Y", discount_percent=5, max_uses_per_email=-2)


def test_update_promocode_changes_limits(app):
    with app.app_context():
        promo_id = models.add_promocode("UPD", discount_percent=5)
        models.update_promocode(promo_id, "UPD", discount_percent=5, max_uses=4, max_uses_per_email=2)
        row = models.get_promocode("UPD")

        assert row["max_uses"] == 4
        assert row["max_uses_per_email"] == 2


def test_patch_promocode_changes_limits(client):
    promo = make_promo(client)

    response = client.patch(
        f"/api/v1/promocodes/{promo['id']}",
        json={"max_uses": 5, "max_uses_per_email": 2},
    )

    assert response.status_code == 200
    assert response.get_json()["max_uses"] == 5
    assert response.get_json()["max_uses_per_email"] == 2


def test_duplicate_promocode_is_case_and_space_insensitive(app):
    with app.app_context():
        models.add_promocode("  summer  ", discount_percent=10)

        with pytest.raises(sqlite3.IntegrityError):
            models.add_promocode("SUMMER", discount_percent=5)


def test_promocode_limit_rejects_too_large_value(app):
    with app.app_context():
        with pytest.raises(ValueError):
            models.add_promocode("BIG", discount_percent=5, max_uses=1_000_001)


def test_init_db_migrates_old_promocodes_table(app, tmp_path, monkeypatch):
    old_db = tmp_path / "old.sqlite"
    connection = sqlite3.connect(old_db)
    connection.execute(
        "CREATE TABLE promocodes (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, "
        "discount_percent REAL NOT NULL DEFAULT 0, discount_amount REAL NOT NULL DEFAULT 0, "
        "min_order REAL NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, expires_at TEXT)"
    )
    connection.execute("INSERT INTO promocodes (code, discount_percent) VALUES ('OLD', 10)")
    connection.commit()
    connection.close()

    monkeypatch.setitem(app.config, "DATABASE", str(old_db))
    with app.app_context():
        models.init_db()
        row = models.get_promocode("OLD")

        assert row["max_uses"] is None
        assert row["max_uses_per_email"] is None
        assert row["used_count"] == 0
        models.close_db()
