# Документація REST API

Базові адреси:

- API v1: `/api/v1`
- API v2: `/api/v2`
- Swagger UI: `/apidocs/`
- OpenAPI JSON: `/apispec_1.json`

Усі JSON-відповіді кодуються UTF-8. Формат помилки:

```json
{
  "error": {
    "code": 404,
    "message": "Товар не знайдено",
    "details": {}
  }
}
```

## Загальні системні endpoints

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/health` | Публічно | Перевірка Flask і SQLite |
| GET | `/apispec_1.json` | Публічно | OpenAPI-специфікація |

Приклад:

```bash
curl http://localhost/health
```

```json
{"database":"connected","status":"healthy"}
```

## Товари

### `GET /api/v1/products`

Повертає масив активних товарів або пагінований об'єкт.
Параметри: `q`, `category_id`, `min_price`, `max_price`, `on_sale`,
`sort`, `include_inactive`, `page`, `per_page`.

```bash
curl "http://localhost/api/v1/products?q=phone&sort=price&page=1&per_page=12"
```

```json
{
  "data": [],
  "meta": {"page": 1, "per_page": 12, "total": 0, "pages": 0}
}
```

### `GET /api/v1/products/suggestions?q=...`

Повертає автодоповнення для пошуку. Запит має містити щонайменше 2 символи.

```bash
curl "http://localhost/api/v1/products/suggestions?q=ph"
```

```json
[{"id":1,"name":"Phone","price":1000,"discount_percent":10,"final_price":900,"image_url":null}]
```

### `GET /api/v1/products/{product_id}`

```bash
curl http://localhost/api/v1/products/1
```

```json
{"id":1,"name":"Phone","price":1000,"discount_percent":10,"stock":5,"is_active":true,"final_price":900,"category_id":null,"category_name":null,"image_url":null}
```

### `POST /api/v1/products`

Потребує адміністратора.

```bash
curl -X POST http://localhost/api/v1/products \
  -H "Content-Type: application/json" \
  -d '{"name":"Phone","price":1000,"discount_percent":10,"stock":5,"category_id":null,"is_active":true}'
```

Відповідь: `201` з даними створеного товару.

### `PUT /api/v1/products/{product_id}`

Повне оновлення товару. Потребує администратора.

```bash
curl -X PUT http://localhost/api/v1/products/1 \
  -H "Content-Type: application/json" \
  -d '{"name":"Phone","price":950,"discount_percent":5,"stock":4,"category_id":1,"is_active":true}'
```

Відповідь: `200` з оновленим товаром.

### `PATCH /api/v1/products/{product_id}`

Часткове оновлення переданих полів.

```bash
curl -X PATCH http://localhost/api/v1/products/1 \
  -H "Content-Type: application/json" \
  -d '{"price":899,"discount_percent":15}'
```

Відповідь: `200`.

### `DELETE /api/v1/products/{product_id}`

М'яке видалення — товар стає неактивним. Відповідь: `204`.

### `DELETE /api/v1/products/{product_id}/permanent`

Остаточне видалення неактивного товару, якого немає в історії замовлень.
Відповідь: `204`, `409` при конфлікті.

### `POST /api/v1/products/{product_id}/image`

Завантаження основного зображення у форматі `multipart/form-data`.

```bash
curl -X POST http://localhost/api/v1/products/1/image \
  -F "image_file=@phone.jpg"
```

Відповідь: `200` з даними товару.

### Медіафайли товару

| Метод | Endpoint | Опис |
|---|---|---|
| GET | `/api/v1/products/{product_id}/media` | Список медіафайлів |
| POST | `/api/v1/products/{product_id}/media` | Додати медіафайл |
| GET | `/api/v1/product-media/{media_id}` | Отримати бінарне зображення |
| PATCH | `/api/v1/product-media/{media_id}/primary` | Позначити головним |
| DELETE | `/api/v1/product-media/{media_id}` | Видалити |

Приклад завантаження:

```bash
curl -X POST http://localhost/api/v1/products/1/media \
  -F "image_file=@phone-back.jpg"
```

```json
{"id":2,"product_id":1,"is_primary":false,"position":1,"url":"/api/v1/product-media/2","created_at":"2026-12-10 12:00:00"}
```

## Категорії

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v1/categories` | Публічно | Список категорій |
| GET | `/api/v1/categories/{id}` | Публічно | Категорія за ID |
| POST | `/api/v1/categories` | Admin | Створення |
| PUT | `/api/v1/categories/{id}` | Admin | Оновлення |
| DELETE | `/api/v1/categories/{id}` | Admin | Видалення |

Приклад створення:

```bash
curl -X POST http://localhost/api/v1/categories \
  -H "Content-Type: application/json" \
  -d '{"name":"Смартфони","parent_id":null}'
```

```json
{"id":1,"name":"Смартфони","parent_id":null,"parent_name":null}
```

Відповідь на оновлення: `200`; видалення: `204`.

## Замовлення

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v1/orders` | Admin | Список замовлень |
| GET | `/api/v1/orders/{id}` | Admin | Замовлення з позиціями |
| POST | `/api/v1/orders` | Авторизований користувач | Створення |
| PATCH | `/api/v1/orders/{id}/status` | Admin | Зміна статусу |
| DELETE | `/api/v1/orders/{id}` | Admin | Видалення |

Статуси: `Нове`, `В обробці`, `Відправлено`, `Доставлено`, `Скасовано`.

Приклад створення:

```bash
curl -X POST http://localhost/api/v1/orders \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","address":"Київ","promo_code":"SALE10","items":[{"product_id":1,"quantity":2}]}'
```

```json
{
  "id": 1,
  "email": "user@example.com",
  "address": "Київ",
  "status": "Нове",
  "subtotal": 2000,
  "discount_amount": 200,
  "total_price": 1800,
  "promo_code": "SALE10",
  "items": [{"product_id":1,"quantity":2,"unit_price":1000}]
}
```

Приклад зміни статусу:

```bash
curl -X PATCH http://localhost/api/v1/orders/1/status \
  -H "Content-Type: application/json" \
  -d '{"status":"Відправлено"}'
```

Відповідь: `200` з повним замовленням.

## Промокоди

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v1/promocodes` | Admin | Список |
| POST | `/api/v1/promocodes` | Admin | Створення |
| GET | `/api/v1/promocodes/{code}/validate` | Публічно | Перевірка промокоду |
| DELETE | `/api/v1/promocodes/{id}` | Admin | Видалення |

Приклад створення:

```bash
curl -X POST http://localhost/api/v1/promocodes \
  -H "Content-Type: application/json" \
  -d '{"code":"SALE10","discount_percent":10,"min_order":500,"active":true,"max_uses":100,"max_uses_per_email":1}'
```

```json
{"id":1,"code":"SALE10","discount_percent":10,"discount_amount":0,"min_order":500,"active":true,"used_count":0,"uses_left":100}
```

Приклад перевірки:

```bash
curl "http://localhost/api/v1/promocodes/SALE10/validate?subtotal=1000&email=user@example.com"
```

```json
{"valid":true,"code":"SALE10","discount":100,"total":900}
```

Невірний промокод повертає `404`; промокод без права застосування — `200`
із `{ "valid": false, "reason": "..." }`.

## Відгуки товарів

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v1/products/{id}/reviews` | Публічно | Відгуки товару |
| POST | `/api/v1/products/{id}/reviews` | Покупець | Створення відгуку |
| GET | `/api/v1/product-reviews` | Admin | Усі відгуки |
| DELETE | `/api/v1/product-reviews/{id}` | Admin | Видалення відгуку |

Приклад створення:

```bash
curl -X POST http://localhost/api/v1/products/1/reviews \
  -H "Content-Type: application/json" \
  -d '{"rating":5,"text":"Чудова якість"}'
```

```json
{"id":1,"product_id":1,"rating":5,"text":"Чудова якість","author_name":"Користувач"}
```

Відповідь `401`, якщо користувач не увійшов; `403`, якщо він не купив товар;
`409`, якщо відгук уже залишено.

## Зворотний зв'язок

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v1/feedback` | Admin | Список повідомлень |
| POST | `/api/v1/feedback` | Публічно | Створення повідомлення |
| DELETE | `/api/v1/feedback/{id}` | Admin | Видалення |

Приклад:

```bash
curl -X POST http://localhost/api/v1/feedback \
  -H "Content-Type: application/json" \
  -d '{"name":"Олена","email":"olena@example.com","message":"Дякую за зручний магазин"}'
```

```json
{"id":1,"name":"Олена","email":"olena@example.com","message":"Дякую за зручний магазин","created_at":"2026-12-10 12:00:00"}
```

## Аналітика

### `GET /api/v1/admin/analytics`

Потребує адміністратора.

```bash
curl http://localhost/api/v1/admin/analytics
```

Повертає агреговану аналітику товарів, замовлень і продажів.

## API v2

| Метод | Endpoint | Доступ | Опис |
|---|---|---|---|
| GET | `/api/v2/health` | Публічно | Перевірка API v2 |
| GET | `/api/v2/products?page=&per_page=` | Публічно | Пагінований список товарів |
| GET | `/api/v2/orders?page=&per_page=&status=` | Admin | Пагінований список замовлень |
| GET | `/api/v2/categories` | Публічно | Дерево категорій |

Формат пагінації v2:

```json
{
  "data": [],
  "meta": {
    "page": 1,
    "per_page": 12,
    "total": 0,
    "pages": 0
  }
}
```
