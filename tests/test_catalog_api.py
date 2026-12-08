import sqlite3

import models


def test_get_products_returns_200(client):
    response = client.get("/api/v1/products")

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)


def test_product_suggestions_require_two_chars_and_only_active_products(client):
    client.post(
        "/api/v1/products",
        json={"name": "Аніме фігурка Наруто", "price": 700},
    )
    archived = client.post(
        "/api/v1/products",
        json={"name": "Аніме фігурка Саске", "price": 650},
    ).get_json()
    client.delete(f"/api/v1/products/{archived['id']}")

    short = client.get(
        "/api/v1/products/suggestions?q=а"
    )
    matches = client.get(
        "/api/v1/products/suggestions?q=фіг"
    )

    assert short.status_code == 200
    assert short.get_json() == []
    assert matches.status_code == 200
    assert matches.get_json()[0]["name"] == "Аніме фігурка Наруто"


def test_products_support_v1_pagination(client):
    for index in range(15):
        client.post(
            "/api/v1/products",
            json={"name": f"Товар {index}", "price": 10 + index}
        )

    response = client.get("/api/v1/products?page=2&per_page=12")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body["data"]) == 3
    assert body["meta"] == {
        "page": 2,
        "per_page": 12,
        "total": 15,
        "pages": 2
    }


def test_products_support_v2_pagination(client):
    for index in range(13):
        client.post(
            "/api/v1/products",
            json={"name": f"Товар {index}", "price": 10 + index}
        )

    response = client.get("/api/v2/products?page=2&per_page=12")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body["data"]) == 1
    assert body["meta"]["page"] == 2
    assert body["meta"]["per_page"] == 12
    assert body["meta"]["total"] == 13


def test_create_product_returns_201(client):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "Чай",
            "price": 50
        }
    )

    assert response.status_code == 201
    assert response.get_json()["name"] == "Чай"


def test_product_stock_can_be_created_and_updated(client):
    created = client.post(
        "/api/v1/products",
        json={"name": "Чай", "price": 50, "stock": 5},
    )
    product_id = created.get_json()["id"]

    assert created.get_json()["stock"] == 5

    updated = client.patch(
        f"/api/v1/products/{product_id}",
        json={"stock": 8},
    )

    assert updated.status_code == 200
    assert updated.get_json()["stock"] == 8


def test_product_can_be_soft_deleted_and_restored(client):
    created = client.post(
        "/api/v1/products",
        json={"name": "Архівний товар", "price": 50},
    )
    product_id = created.get_json()["id"]

    deleted = client.delete(f"/api/v1/products/{product_id}")

    assert deleted.status_code == 204
    assert client.get(f"/api/v1/products/{product_id}").status_code == 404
    assert client.get("/api/v1/products").get_json() == []

    archived = client.get(
        "/api/v1/products?include_inactive=true"
    ).get_json()[0]
    assert archived["id"] == product_id
    assert archived["is_active"] == 0

    restored = client.patch(
        f"/api/v1/products/{product_id}",
        json={"is_active": True},
    )

    assert restored.status_code == 200
    assert restored.get_json()["is_active"] == 1
    assert client.get(f"/api/v1/products/{product_id}").status_code == 200


def test_permanent_delete_requires_deactivation_and_removes_unreferenced_product(client):
    created = client.post(
        "/api/v1/products",
        json={"name": "Товар для видалення", "price": 50},
    )
    product_id = created.get_json()["id"]

    active_delete = client.delete(
        f"/api/v1/products/{product_id}/permanent"
    )
    assert active_delete.status_code == 409
    assert client.get(f"/api/v1/products/{product_id}").status_code == 200

    assert client.delete(
        f"/api/v1/products/{product_id}"
    ).status_code == 204
    deleted = client.delete(
        f"/api/v1/products/{product_id}/permanent"
    )

    assert deleted.status_code == 204
    assert client.get(
        f"/api/v1/products/{product_id}?include_inactive=true"
    ).status_code == 404


def test_existing_products_are_active_after_schema_migration(app, tmp_path):
    database_path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE products ("
            "id INTEGER PRIMARY KEY, name TEXT NOT NULL, "
            "price REAL NOT NULL, image TEXT)"
        )
        connection.execute(
            "INSERT INTO products (name, price, image) VALUES (?, ?, ?)",
            ("Старий товар", 25, ""),
        )

    original_database = app.config["DATABASE"]
    app.config["DATABASE"] = str(database_path)
    try:
        with app.app_context():
            models.init_db()
            product = models.get_product(1)
            assert product["name"] == "Старий товар"
            assert product["is_active"] == 1
    finally:
        app.config["DATABASE"] = original_database


def test_product_page_shows_large_image_and_discounted_price(client):
    created = client.post(
        "/api/v1/products",
        json={
            "name": "Знижений товар",
            "price": 100,
            "discount_percent": 15,
            "image": "https://example.com/product.jpg",
            "stock": 2,
        },
    )
    product_id = created.get_json()["id"]

    response = client.get(f"/product/{product_id}")

    assert response.status_code == 200
    assert b"https://example.com/product.jpg" in response.data
    assert b"85.00 \xd0\xb3\xd1\x80\xd0\xbd" in response.data
    assert b"100.00 \xd0\xb3\xd1\x80\xd0\xbd" in response.data
    assert b"-15%" in response.data


def test_product_page_returns_404_for_missing_product(client):
    assert client.get("/product/999999").status_code == 404


def test_similar_products_use_category_and_exclude_current(app, client):
    with app.app_context():
        category_id = models.add_category("Аніме")
        current_id = models.add_product(
            "Основна фігурка",
            500,
            category_id=category_id,
        )
        models.add_product(
            "Схожа фігурка",
            450,
            category_id=category_id,
        )
        models.add_product(
            "Інша категорія",
            300,
            category_id=models.add_category("Книги"),
        )

        similar = models.get_similar_products(current_id)

    assert [item["name"] for item in similar] == ["Схожа фігурка"]


def test_product_page_shows_similar_products(app, client):
    with app.app_context():
        category_id = models.add_category("Аксесуари")
        models.add_product(
            "Брелок",
            100,
            category_id=category_id,
        )
        current_id = models.add_product(
            "Чохол",
            250,
            category_id=category_id,
        )

    response = client.get(f"/product/{current_id}")

    assert response.status_code == 200
    assert "Схожі товари".encode() in response.data
    assert "Брелок".encode() in response.data


def test_create_product_with_invalid_price_returns_400(client):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "Чай",
            "price": -5
        }
    )

    assert response.status_code == 400


def test_get_missing_product_returns_404(client):
    response = client.get("/api/v1/products/999999")

    assert response.status_code == 404


def test_create_category_returns_201(client):
    response = client.post(
        "/api/v1/categories",
        json={
            "name": "Електроніка"
        }
    )

    assert response.status_code == 201
    assert response.get_json()["name"] == "Електроніка"


def test_get_missing_category_returns_404(client):
    response = client.get("/api/v1/categories/999999")

    assert response.status_code == 404


def test_missing_html_page_uses_custom_error_page(app, guest_client):
    response = guest_client.get("/missing-page")

    assert response.status_code == 404
    assert b"404" in response.data
    assert "Сторінку не знайдено".encode() in response.data
    assert b"/shop" in response.data


def test_missing_api_page_keeps_json_error_format(guest_client):
    response = guest_client.get("/api/v1/missing-page")

    assert response.status_code == 404
    assert response.content_type.startswith("application/json")
    assert response.get_json()["error"]["code"] == 404


def test_method_not_allowed_uses_custom_error_page(guest_client):
    response = guest_client.post("/")

    assert response.status_code == 405
    assert b"405" in response.data
    assert "Метод недоступний".encode() in response.data


def test_feedback_is_in_footer_not_top_navigation(guest_client):
    response = guest_client.get("/")

    assert b'href="/feedback"' in response.data
    assert b'border-accent/20' not in response.data
    assert b'id="menu"' in response.data
    menu_start = response.data.index(b'id="menu"')
    menu_end = response.data.index(b'</ul>', menu_start)
    assert b'href="/feedback"' not in response.data[menu_start:menu_end]


def test_favorites_page_and_navigation_are_available(guest_client):
    response = guest_client.get("/favorites")

    assert response.status_code == 200
    assert "Обране".encode() in response.data
    assert b"favorites-page.js" in response.data
    assert b'href="/favorites"' in guest_client.get("/").data


def test_compare_page_and_navigation_are_available(guest_client):
    response = guest_client.get("/compare")

    assert response.status_code == 200
    assert "Порівняння".encode() in response.data
    assert b"compare-page.js" in response.data
    assert b'href="/compare"' in guest_client.get("/").data
