# Документація бази даних

Система використовує SQLite. Основний файл локальної бази — `db.sqlite`.
У Docker база знаходиться за `/app/data/db.sqlite` у volume `sqlite_data`.

## ER-діаграма

```mermaid
erDiagram
    USERS ||--o{ ORDERS : creates
    USERS ||--o{ PRODUCT_REVIEWS : writes
    CATEGORIES ||--o{ CATEGORIES : contains
    CATEGORIES ||--o{ PRODUCTS : groups
    PRODUCTS ||--o{ PRODUCT_MEDIA : has
    PRODUCTS ||--o{ PRODUCT_REVIEWS : receives
    PRODUCTS ||--o{ ORDER_ITEMS : includes
    ORDERS ||--|{ ORDER_ITEMS : contains

    USERS {
        INTEGER id PK
        TEXT email UK
        TEXT name
        TEXT address
        TEXT password_hash
        TEXT role
        TEXT created_at
    }
    CATEGORIES {
        INTEGER id PK
        TEXT name
        INTEGER parent_id FK
    }
    PRODUCTS {
        INTEGER id PK
        TEXT name
        REAL price
        TEXT image
        BLOB image_data
        TEXT image_mimetype
        REAL discount_percent
        INTEGER stock
        INTEGER category_id FK
        INTEGER is_active
    }
    PRODUCT_MEDIA {
        INTEGER id PK
        INTEGER product_id FK
        BLOB data
        TEXT mimetype
        INTEGER is_primary
        INTEGER position
        TEXT created_at
    }
    ORDERS {
        INTEGER id PK
        TEXT email
        TEXT address
        REAL total_price
        TEXT status
        TEXT date
        REAL subtotal
        REAL discount_amount
        TEXT promo_code
        INTEGER user_id FK
    }
    ORDER_ITEMS {
        INTEGER id PK
        INTEGER order_id FK
        INTEGER product_id FK
        INTEGER quantity
        REAL unit_price
    }
    PROMOCODES {
        INTEGER id PK
        TEXT code UK
        REAL discount_percent
        REAL discount_amount
        REAL min_order
        INTEGER active
        TEXT expires_at
        INTEGER max_uses
        INTEGER max_uses_per_email
    }
    PRODUCT_REVIEWS {
        INTEGER id PK
        INTEGER product_id FK
        INTEGER user_id FK
        INTEGER rating
        TEXT text
        TEXT created_at
    }
    FEEDBACK {
        INTEGER id PK
        TEXT name
        TEXT email
        TEXT message
        TEXT created_at
    }
```

## Опис таблиць

### `users`

| Поле | Тип | Обмеження | Опис |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY | Ідентифікатор |
| `email` | TEXT | UNIQUE, NOCASE | Email користувача |
| `name` | TEXT | NOT NULL | Ім'я |
| `address` | TEXT | NOT NULL, default `''` | Адреса доставки |
| `password_hash` | TEXT | NOT NULL | Хеш пароля |
| `role` | TEXT | `customer` або `admin` | Роль |
| `created_at` | TEXT | NOT NULL | Дата створення |

### `categories`

Ієрархічна таблиця. `parent_id` посилається на іншу категорію або дорівнює `NULL`.

### `products`

Містить назву, ціну, знижку, залишок і активність товару.
`category_id` посилається на `categories(id)`. Видалення категорії встановлює
`category_id` у `NULL`.

### `product_media`

Додаткові бінарні зображення товарів. Одне зображення позначене `is_primary = 1`.

### `orders`

Зберігає email і адресу покупця, промокод, проміжну суму, знижку,
остаточну суму та статус замовлення.

### `order_items`

Зв'язкова таблиця замовлення й товарів. `unit_price` зберігає ціну саме на момент
оформлення замовлення.

### `promocodes`

Може містити відсоткову або фіксовану знижку. Підтримуються мінімальна
сума замовлення, термін дії і ліміти загального чи персонального використання.

### `product_reviews`

Кожний користувач може залишити лише один відгук для товару завдяки
обмеженню `UNIQUE(product_id, user_id)`. Рейтинг від 1 до 5.

### `feedback`

Повідомлення форми зворотного зв'язку без зв'язку з обліковим записом.

## Індекси

Створюються наступні індекси:

```text
idx_products_active_category — (is_active, category_id)
idx_orders_user             — (user_id)
idx_orders_status_date      — (status, date)
idx_order_items_order       — (order_id)
idx_order_items_product     — (product_id)
idx_product_reviews_product — (product_id)
idx_product_media_product   — (product_id, is_primary, position)
```

## Міграції

Схема створюється методом `models.init_db()`. Для підтримки старих баз
застосунок перевіряє відсутні поля й автоматично додає нові колонки
через `ALTER TABLE`, а потім створює індекси.
