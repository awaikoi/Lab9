import re

import models


def get_csrf(client, path):
    response = client.get(path)
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    return match.group(1).decode() if match else ""


def register_customer(client, email="reviewer@example.com"):
    csrf = get_csrf(client, "/register")
    return client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "Покупець",
            "email": email,
            "address": "м. Луцьк",
            "password": "customer-password-123",
        },
    )


def test_product_reviews_are_public_and_empty(client, guest_client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()

    response = guest_client.get(
        f"/api/v1/products/{product['id']}/reviews"
    )

    assert response.status_code == 200
    assert response.get_json()["average"] == 0
    assert response.get_json()["count"] == 0
    assert response.get_json()["reviews"] == []
    assert response.get_json()["can_review"] is False


def test_guest_cannot_create_product_review(guest_client, client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()

    response = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 5, "text": "Чудова фігурка"},
    )

    assert response.status_code == 401


def test_customer_needs_purchase_before_review(guest_client, client):
    register_customer(guest_client)
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()

    response = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 5, "text": "Чудова фігурка"},
    )

    assert response.status_code == 403


def test_customer_can_review_purchased_product_and_average_updates(app, guest_client, client):
    register_customer(guest_client)
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()
    guest_client.post(
        "/api/v1/orders",
        json={
            "email": "reviewer@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )

    response = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 5, "text": "Дуже гарна якість"},
    )

    assert response.status_code == 201
    assert response.get_json()["rating"] == 5
    assert response.get_json()["author_name"] == "Покупець"

    duplicate = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 4, "text": "Ще один відгук"},
    )
    assert duplicate.status_code == 409

    public = guest_client.get(
        f"/api/v1/products/{product['id']}/reviews"
    ).get_json()
    assert public["average"] == 5
    assert public["count"] == 1
    assert public["can_review"] is False


def test_review_rating_validation(guest_client, client):
    register_customer(guest_client)
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()
    guest_client.post(
        "/api/v1/orders",
        json={
            "email": "reviewer@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )

    response = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 7, "text": "Занадто висока оцінка"},
    )

    assert response.status_code == 400
    assert "rating" in response.get_json()["error"]["details"]


def test_admin_can_list_and_delete_product_review(client, guest_client):
    register_customer(guest_client)
    product = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 500, "stock": 5},
    ).get_json()
    guest_client.post(
        "/api/v1/orders",
        json={
            "email": "reviewer@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    created = guest_client.post(
        f"/api/v1/products/{product['id']}/reviews",
        json={"rating": 4, "text": "Корисна покупка"},
    ).get_json()

    listed = client.get("/api/v1/product-reviews")
    assert listed.status_code == 200
    assert len(listed.get_json()) == 1

    deleted = client.delete(
        f"/api/v1/product-reviews/{created['id']}"
    )
    assert deleted.status_code == 204
    assert guest_client.get(
        f"/api/v1/products/{product['id']}/reviews"
    ).get_json()["count"] == 0
