from io import BytesIO


PNG_HEADER = b"\x89PNG\r\n\x1a\n"


def test_product_media_starts_empty_and_is_public(client, guest_client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Медіа товар", "price": 100, "stock": 2},
    ).get_json()

    response = guest_client.get(
        f"/api/v1/products/{product['id']}/media"
    )

    assert response.status_code == 200
    assert response.get_json() == []


def test_primary_media_is_used_as_product_image_url(client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Медіа товар", "price": 100, "stock": 2},
    ).get_json()
    first = client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER + b"first"), "first.png")},
        content_type="multipart/form-data",
    ).get_json()
    second = client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER + b"second"), "second.png")},
        content_type="multipart/form-data",
    ).get_json()

    before = client.get(f"/api/v1/products/{product['id']}").get_json()
    assert before["image_url"] == f"/api/v1/product-media/{first['id']}"

    client.patch(
        f"/api/v1/product-media/{second['id']}/primary"
    )
    after = client.get(f"/api/v1/products/{product['id']}").get_json()
    assert after["image_url"] == f"/api/v1/product-media/{second['id']}"


def test_product_page_prefers_primary_media(client, guest_client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Медіа товар", "price": 100, "stock": 2},
    ).get_json()
    first = client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER + b"first"), "first.png")},
        content_type="multipart/form-data",
    ).get_json()

    response = guest_client.get(f"/product/{product['id']}")

    assert response.status_code == 200
    assert f'/api/v1/product-media/{first["id"]}'.encode() in response.data
    assert "Зображення товару відсутнє".encode() not in response.data


def test_admin_can_upload_primary_switch_and_delete_media(client, guest_client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Медіа товар", "price": 100, "stock": 2},
    ).get_json()

    first = client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER + b"first"), "first.png")},
        content_type="multipart/form-data",
    )
    second = client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER + b"second"), "second.png")},
        content_type="multipart/form-data",
    )

    assert first.status_code == 201
    assert first.get_json()["is_primary"] is True
    assert second.status_code == 201
    assert second.get_json()["is_primary"] is False

    switched = client.patch(
        f"/api/v1/product-media/{second.get_json()['id']}/primary"
    )
    assert switched.status_code == 200
    assert switched.get_json()["is_primary"] is True

    media = guest_client.get(
        f"/api/v1/products/{product['id']}/media"
    ).get_json()
    assert media[0]["id"] == second.get_json()["id"]
    assert media[0]["is_primary"] is True

    image = guest_client.get(
        f"/api/v1/product-media/{second.get_json()['id']}"
    )
    assert image.status_code == 200
    assert image.content_type == "image/png"

    deleted = client.delete(
        f"/api/v1/product-media/{second.get_json()['id']}"
    )
    assert deleted.status_code == 204

    remaining = guest_client.get(
        f"/api/v1/products/{product['id']}/media"
    ).get_json()
    assert len(remaining) == 1
    assert remaining[0]["is_primary"] is True


def test_customer_cannot_manage_product_media(guest_client, client):
    product = client.post(
        "/api/v1/products",
        json={"name": "Медіа товар", "price": 100, "stock": 2},
    ).get_json()

    upload = guest_client.post(
        f"/api/v1/products/{product['id']}/media",
        data={"image_file": (BytesIO(PNG_HEADER), "test.png")},
        content_type="multipart/form-data",
    )

    assert upload.status_code == 401
