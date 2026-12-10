# Архітектура системи

## Загальна схема

```mermaid
flowchart LR
    U[Користувач<br/>браузер] -->|HTTP/HTTPS| N[Nginx<br/>порт 80]
    U -->|Development<br/>порт 5000| F
    N -->|proxy_pass| F[Flask application<br/>app.py]
    N -->|/static/| S[Static files<br/>CSS, JavaScript]

    F --> B[Blueprints<br/>auth, shop, admin, feedback]
    F --> API[REST API<br/>v1 і v2]
    F --> V[Jinja2 templates]

    B --> M[Модуль даних<br/>models.py]
    API --> M
    M --> D[(SQLite<br/>db.sqlite)]
```

## Основні компоненти

### `app.py`

Точка входу застосунку. Створює Flask-об’єкт, завантажує конфігурацію,
реєструє Blueprints, Swagger UI, обробники помилок і middleware.

### `routes/`

Маршрути розділені за предметними областями:

- `routes/auth.py` — реєстрація, вхід, профіль і сесії;
- `routes/shop.py` — каталог, товар, кошик, обране й порівняння;
- `routes/admin.py` — панель адміністратора;
- `routes/feedback.py` — форма зворотного зв'язку;
- `routes/api/` — REST API.

### `models.py`

Містить SQL-схему, міграції й функції доступу до SQLite. Це єдиний
операційний шар для роботи з базою даних.

### `templates/` і `static/`

Jinja2 відображує HTML-сторінки. JavaScript викликає REST API і реалізує
клієнтську логіку кошика, обраного, порівняння та адміністративних таблиць.

### Контейнеризація

```mermaid
flowchart TD
    C[Docker Compose] --> W[web<br/>Flask, порт 5000]
    C --> G[nginx<br/>порт 80]
    G --> W
    W --> V[(Docker volume<br/>sqlite_data)]
```

У production-like конфігурації Nginx є публічною точкою входу.
У development-конфігурації застосунок запускається напряму з bind mount
поточної директорії та опціональною автозміною коду.

## Потік запиту

```mermaid
sequenceDiagram
    participant Browser as Браузер
    participant Nginx
    participant Flask
    participant Model as models.py
    participant DB as SQLite

    Browser->>Nginx: HTTP-запит
    Nginx->>Flask: proxy-запит
    Flask->>Model: Виклик функції даних
    Model->>DB: SQL-запит
    DB-->>Model: Рядки даних
    Model-->>Flask: Результат
    Flask-->>Nginx: HTML або JSON
    Nginx-->>Browser: HTTP-відповідь
```

## Міжвійові елементи безпеки

- перевірка автентифікації та ролі;
- перевірка CSRF-токена для форм;
- перевірка `Origin` для небезпечних API-запитів;
- захисні HTTP-заголовки;
- HttpOnly і SameSite-сеанс;
- обмеження розміру тіла запиту;
- уніфікований формат помилок API.
