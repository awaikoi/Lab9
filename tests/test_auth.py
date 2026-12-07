import re
from io import BytesIO

import models


def csrf_from(response):
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match
    return match.group(1).decode()


def register_customer(client, email="buyer@example.com"):
    page = client.get("/register")
    response = client.post(
        "/register",
        data={
            "csrf_token": csrf_from(page),
            "name": "Покупець",
            "email": email,
            "address": "м. Луцьк",
            "password": "customer-password-123",
        },
    )
    return response


def test_registration_creates_customer_and_logs_them_in(guest_client):
    response = register_customer(guest_client)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    profile = guest_client.get("/profile")
    assert profile.status_code == 200
    assert "Покупець".encode() in profile.data


def test_registration_from_checkout_returns_customer_to_cart(guest_client):
    registration_page = guest_client.get("/register?next=/cart")
    response = guest_client.post(
        "/register?next=/cart",
        data={
            "csrf_token": csrf_from(registration_page),
            "name": "Покупець",
            "email": "buyer@example.com",
            "address": "м. Луцьк",
            "password": "customer-password-123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/cart")


def test_guest_cart_prompts_login_and_keeps_return_path(guest_client):
    response = guest_client.get("/cart")

    assert response.status_code == 200
    assert b"/login?next=/cart" in response.data
    assert b"/register?next=/cart" in response.data
    assert "Оформити замовлення".encode() not in response.data


def test_guest_cannot_create_orders_via_api(admin_client, guest_client):
    product = admin_client.post(
        "/api/v1/products",
        json={"name": "Товар", "price": 25, "stock": 2},
    ).get_json()

    response = guest_client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )

    assert response.status_code == 401
    assert "увійдіть" in response.get_json()["error"]["message"]


def test_registration_rejects_missing_csrf_token(guest_client):
    response = guest_client.post(
        "/register",
        data={
            "name": "Покупець",
            "email": "buyer@example.com",
            "password": "customer-password-123",
        },
    )

    assert response.status_code == 400


def test_customer_can_login_after_logging_out(guest_client):
    register_customer(guest_client)
    profile = guest_client.get("/profile")
    guest_client.post(
        "/logout",
        data={"csrf_token": csrf_from(profile)},
    )

    login_page = guest_client.get("/login")
    response = guest_client.post(
        "/login",
        data={
            "csrf_token": csrf_from(login_page),
            "email": "buyer@example.com",
            "password": "customer-password-123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert guest_client.get("/profile").status_code == 200


def test_login_rejects_external_redirect_target(guest_client):
    register_customer(guest_client)
    profile = guest_client.get("/profile")
    guest_client.post("/logout", data={"csrf_token": csrf_from(profile)})

    login_page = guest_client.get("/login?next=%2F%5Cevil.test")
    response = guest_client.post(
        "/login?next=%2F%5Cevil.test",
        data={
            "csrf_token": csrf_from(login_page),
            "email": "buyer@example.com",
            "password": "customer-password-123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")


def test_profile_update_requires_csrf_token(guest_client):
    register_customer(guest_client)

    response = guest_client.post(
        "/profile",
        data={"name": "Оновлене ім'я", "address": "Нова адреса"},
    )

    assert response.status_code == 400


def test_customer_can_update_profile(app, guest_client):
    register_customer(guest_client)
    profile = guest_client.get("/profile")

    response = guest_client.post(
        "/profile",
        data={
            "csrf_token": csrf_from(profile),
            "name": "Оновлений покупець",
            "address": "Нова адреса",
        },
    )

    assert response.status_code == 302
    with app.app_context():
        assert models.get_user_by_email("buyer@example.com")["name"] == "Оновлений покупець"
    assert "Оновлений покупець".encode() in guest_client.get("/profile").data
    assert "Нова адреса".encode() in guest_client.get("/profile").data


def test_login_and_customer_checkout_are_linked_to_profile(app, guest_client, admin_client):
    register_customer(guest_client)
    product = admin_client.post(
        "/api/v1/products",
        json={"name": "Товар", "price": 25, "stock": 2},
    ).get_json()

    result = guest_client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк, вул. Шевченка, 1",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )

    assert result.status_code == 201
    assert "user_id" not in result.get_json()
    with app.app_context():
        orders = models.get_user_orders(
            models.get_user_by_email("buyer@example.com")["id"]
        )
    assert len(orders) == 1
    assert orders[0]["id"] == result.get_json()["id"]


def test_customer_can_view_own_order_details_only(app, guest_client, admin_client):
    register_customer(guest_client)
    product = admin_client.post(
        "/api/v1/products",
        json={
            "name": "Улюблена фігурка",
            "price": 125,
            "stock": 2,
        },
    ).get_json()
    uploaded = admin_client.post(
        f"/api/v1/products/{product['id']}/image",
        data={"image_file": (BytesIO(b"\x89PNG\r\n\x1a\nimage"), "figure.png")},
        content_type="multipart/form-data",
    )
    assert uploaded.status_code == 200

    created = guest_client.post(
        "/api/v1/orders",
        json={
            "email": "buyer@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    ).get_json()
    order_id = created["id"]

    details = guest_client.get(f"/profile/orders/{order_id}")
    assert details.status_code == 200
    assert "Улюблена фігурка".encode() in details.data
    image_url = f"/products/{product['id']}/image"
    assert image_url.encode() in details.data
    assert b"125.00" in details.data
    assert f"/profile/orders/{order_id}".encode() in guest_client.get(
        "/profile"
    ).data
    admin_details = admin_client.get(f"/api/v1/orders/{order_id}").get_json()
    assert admin_details["items"][0]["image_url"] == image_url
    image_response = guest_client.get(image_url)
    assert image_response.status_code == 200
    assert image_response.content_type == "image/png"

    other_customer = app.test_client()
    register_customer(other_customer, email="other@example.com")
    assert other_customer.get(f"/profile/orders/{order_id}").status_code == 404

    anonymous = app.test_client()
    response = anonymous.get(f"/profile/orders/{order_id}")
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_customer_cannot_place_order_for_a_different_email(guest_client, admin_client):
    register_customer(guest_client)
    product = admin_client.post(
        "/api/v1/products",
        json={"name": "Товар", "price": 25, "stock": 2},
    ).get_json()

    response = guest_client.post(
        "/api/v1/orders",
        json={
            "email": "someone-else@example.com",
            "address": "м. Луцьк",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )

    assert response.status_code == 400


def test_admin_pages_and_api_require_admin(client, guest_client):
    assert guest_client.get("/admin/").status_code == 404
    assert guest_client.get("/api/v1/orders").status_code == 401
    assert client.get("/admin/").status_code == 200
    assert client.get("/api/v1/orders").status_code == 200


def test_only_admin_can_create_products(client, guest_client):
    payload = {"name": "Товар", "price": 25}

    assert guest_client.post("/api/v1/products", json=payload).status_code == 401
    register_customer(guest_client)
    assert guest_client.post("/api/v1/products", json=payload).status_code == 403
    assert client.post("/api/v1/products", json=payload).status_code == 201


def test_api_demo_is_admin_only_and_legacy_url_redirects(client, guest_client):
    legacy = guest_client.get("/api-demo")
    assert legacy.status_code == 302
    assert legacy.headers["Location"].endswith("/admin/api-demo")
    assert guest_client.get("/admin/api-demo").status_code == 404

    public_home = guest_client.get("/")
    assert "API демо".encode() not in public_home.data

    admin_page = client.get("/admin/api-demo")
    assert admin_page.status_code == 200
    assert "API демо".encode() in admin_page.data


def test_customer_cannot_access_admin_panel_and_admin_profile_redirects(client, guest_client):
    register_customer(guest_client)
    assert guest_client.get("/admin/").status_code == 404
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/")
