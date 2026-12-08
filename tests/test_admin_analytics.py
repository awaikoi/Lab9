import re


def test_admin_analytics_requires_admin(guest_client, client):
    assert guest_client.get("/api/v1/admin/analytics").status_code == 401

    register_page = guest_client.get("/register")
    csrf = re.search(
        rb'name="csrf_token" value="([^"]+)"',
        register_page.data,
    ).group(1).decode()
    guest_client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "Покупець",
            "email": "buyer@example.com",
            "password": "customer-password-123",
        },
    )

    assert guest_client.get("/api/v1/admin/analytics").status_code == 403
    assert client.get("/api/v1/admin/analytics").status_code == 200


def test_admin_analytics_totals_periods_and_popular_products(client):
    first = client.post(
        "/api/v1/products",
        json={"name": "Фігурка", "price": 100, "stock": 10},
    ).get_json()
    second = client.post(
        "/api/v1/products",
        json={"name": "Книга", "price": 50, "stock": 10},
    ).get_json()

    first_order = client.post(
        "/api/v1/orders",
        json={
            "email": "buyer1@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": first["id"], "quantity": 2}],
        },
    ).get_json()
    second_order = client.post(
        "/api/v1/orders",
        json={
            "email": "buyer2@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": second["id"], "quantity": 3}],
        },
    ).get_json()
    client.patch(
        f"/api/v1/orders/{first_order['id']}/status",
        json={"status": "Скасовано"},
    )

    analytics = client.get("/api/v1/admin/analytics").get_json()

    assert analytics["order_count"] == 1
    assert analytics["revenue"] == 150
    assert analytics["average_order"] == 150
    assert analytics["sold_items"] == 3
    assert analytics["period_sales"]["day"]["revenue"] == 150
    assert analytics["period_sales"]["week"]["revenue"] == 150
    assert analytics["period_sales"]["month"]["revenue"] == 150
    assert analytics["popular_products"][0]["name"] == "Книга"
    assert analytics["popular_products"][0]["quantity"] == 3
    assert len(analytics["revenue_chart"]) == 30
    assert sum(point["revenue"] for point in analytics["revenue_chart"]) == 150
