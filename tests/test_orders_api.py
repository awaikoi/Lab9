def create_test_product(client):
    response = client.post(
        "/api/v1/products",
        json={
            "name": "Тестовий товар",
            "price": 50,
            "stock": 100
        }
    )

    assert response.status_code == 201

    return response.get_json()["id"]


def create_test_order(client, product_id):
    return client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк, вул. Шевченка, 1",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 2
                }
            ]
        }
    )


def test_create_order_returns_201(client):
    product_id = create_test_product(client)

    response = create_test_order(client, product_id)

    assert response.status_code == 201
    assert response.get_json()["total_price"] == 100
    assert client.get(f"/api/v1/products/{product_id}").get_json()["stock"] == 98


def test_soft_deleted_product_keeps_order_history_and_cannot_be_reordered(client):
    product_id = create_test_product(client)
    created_order = create_test_order(client, product_id)
    order_id = created_order.get_json()["id"]

    deleted = client.delete(f"/api/v1/products/{product_id}")

    assert deleted.status_code == 204
    order = client.get(f"/api/v1/orders/{order_id}").get_json()
    assert order["items"] == [
        {
            "name": "Тестовий товар",
            "image_url": None,
            "quantity": 2,
            "unit_price": 50.0,
        }
    ]
    permanent_delete = client.delete(
        f"/api/v1/products/{product_id}/permanent"
    )
    assert permanent_delete.status_code == 409
    assert client.get(f"/api/v1/orders/{order_id}").status_code == 200
    assert create_test_order(client, product_id).status_code == 400


def test_create_order_rejects_insufficient_stock_without_creating_order(client):
    product_id = client.post(
        "/api/v1/products",
        json={"name": "Обмежений товар", "price": 50, "stock": 1},
    ).get_json()["id"]

    response = create_test_order(client, product_id)

    assert response.status_code == 400
    assert "Недостатньо" in response.get_json()["error"]["message"]
    assert client.get(f"/api/v1/products/{product_id}").get_json()["stock"] == 1
    assert client.get("/api/v1/orders").get_json() == []


def test_create_order_rolls_back_all_stock_changes_when_one_item_is_unavailable(client):
    first_id = client.post(
        "/api/v1/products",
        json={"name": "Перший товар", "price": 50, "stock": 2},
    ).get_json()["id"]
    second_id = client.post(
        "/api/v1/products",
        json={"name": "Другий товар", "price": 50, "stock": 1},
    ).get_json()["id"]

    response = client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк",
            "items": [
                {"product_id": first_id, "quantity": 1},
                {"product_id": second_id, "quantity": 2},
            ],
        },
    )

    assert response.status_code == 400
    assert client.get(f"/api/v1/products/{first_id}").get_json()["stock"] == 2
    assert client.get(f"/api/v1/products/{second_id}").get_json()["stock"] == 1
    assert client.get("/api/v1/orders").get_json() == []


def test_create_product_rejects_negative_stock(client):
    response = client.post(
        "/api/v1/products",
        json={"name": "Товар", "price": 50, "stock": -1},
    )

    assert response.status_code == 400


def test_create_order_with_invalid_email_returns_400(client):
    product_id = create_test_product(client)

    response = client.post(
        "/api/v1/orders",
        json={
            "email": "not-an-email",
            "address": "м. Луцьк",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 1
                }
            ]
        }
    )

    assert response.status_code == 400


def test_create_order_with_missing_product_returns_400(client):
    response = client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк",
            "items": [
                {
                    "product_id": 999999,
                    "quantity": 1
                }
            ]
        }
    )

    assert response.status_code == 400


def test_get_missing_order_returns_404(client):
    response = client.get("/api/v1/orders/999999")

    assert response.status_code == 404


def test_update_order_status_returns_200(client):
    product_id = create_test_product(client)

    created = create_test_order(client, product_id)
    assert created.status_code == 201

    order_id = created.get_json()["id"]

    response = client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={
            "status": "Відправлено"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "Відправлено"


def test_orders_support_v1_pagination(client):
    product_id = create_test_product(client)
    for _ in range(15):
        create_test_order(client, product_id)

    response = client.get("/api/v1/orders?page=2&per_page=12")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body["data"]) == 3
    assert body["meta"]["total"] == 15
    assert body["meta"]["pages"] == 2


def test_orders_support_v2_pagination(client):
    product_id = create_test_product(client)
    for _ in range(13):
        create_test_order(client, product_id)

    response = client.get("/api/v2/orders?page=2&per_page=12")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body["data"]) == 1
    assert body["meta"]["page"] == 2
    assert body["meta"]["per_page"] == 12
    assert body["meta"]["total"] == 13


def test_pagination_rejects_invalid_parameters(client):
    response = client.get("/api/v2/products?page=0&per_page=12")
    assert response.status_code == 400

    response = client.get("/api/v2/orders?page=1&per_page=101")
    assert response.status_code == 400
