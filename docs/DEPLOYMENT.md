# Документація розгортання

## Необхідне програмне забезпечення

### Локальний запуск

| Компонент | Рекомендована версія |
|---|---|
| Python | 3.13 |
| pip | актуальна версія |
| SQLite | входить до Python / ОС |
| Git | для отримання коду |

Runtime-бібліотеки Python:

```text
attrs==26.1.0
blinker==1.9.0
click==8.5.1
flasgger==0.9.7.1
Flask==3.1.3
itsdangerous==2.2.0
Jinja2==3.1.6
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
MarkupSafe==3.0.4
mistune==3.4.0
packaging==26.3
PyYAML==6.0.3
referencing==0.37.0
rpds-py==2026.9.1
six==1.17.0
Werkzeug==3.1.9
```

Тестові залежності:

```text
pytest
pytest-cov
```

### Docker-розгортання

Потрібні Docker Engine або Docker Desktop із підтримкою Docker Compose v2.
Базові образи:

- `python:3.13-slim`;
- `nginx:alpine`.

## Конфігурація змінних оточення

Створіть `.env`:

```bash
cp .env.example .env
```

Приклад:

```dotenv
SECRET_KEY=replace-with-long-random-value
FLASK_DEBUG=0
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=long-password-123
SESSION_COOKIE_SECURE=0
```

| Змінна | Обов'язкова | Опис |
|---|---|---|
| `SECRET_KEY` | Рекомендовано | Секрет підпису Flask-сесії |
| `FLASK_DEBUG` | Ні | `1` для debug або `0` для звичайного запуску |
| `ADMIN_EMAIL` | Рекомендовано | Email початкового адміністратора |
| `ADMIN_PASSWORD` | Рекомендовано | Пароль адміністратора не менше 12 символів |
| `SESSION_COOKIE_SECURE` | Для HTTPS | `1` для HTTPS і `0` для HTTP |
| `DATABASE` | Ні | Шлях до SQLite-файлу |

`ADMIN_EMAIL` і `ADMIN_PASSWORD` задаються тільки разом.

## Локальне розгортання

```bash
git clone <URL-репозиторію>
cd Lab9

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-test.txt

cp .env.example .env
python app.py
```

Застосунок доступний за `http://localhost:5000/`.

## Docker-розгортання із Nginx

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
```

Перевірка:

```bash
curl http://localhost/health
curl http://localhost/api/v2/health
```

Порти:

- `80` — Nginx і публічний інтерфейс;
- `5000` — внутрішній Flask-порт у Docker мережі.

Дані зберігаються у volume `sqlite_data`.

Перегляд журналів:

```bash
docker compose logs -f web nginx
```

Зупинка:

```bash
docker compose down
```

Повне видалення контейнерів і локальної SQLite-копії:

```bash
docker compose down -v
```

## Development-розгортання

```bash
docker compose -f compose.dev.yaml up --build
```

Застосунок доступний напряму за `http://localhost:5000/`.
Конфігурація підключає поточну папку як bind mount.

## Розгортання з HTTPS

Для production-середовища перед Nginx або всередині Nginx потрібно налаштувати TLS.
Після цього встановіть:

```dotenv
SESSION_COOKIE_SECURE=1
```

Також слід задати постійний випадковий `SECRET_KEY`, обмежити доступ до
Docker volume та налаштувати firewall.

## Резервне копіювання

```bash
./scripts/backup.sh
```

Копія зберігається у `backups/db_YYYYMMDD_HHMMSS.sqlite`.

Відновлення:

```bash
./scripts/restore.sh backups/db_YYYYMMDD_HHMMSS.sqlite
docker compose restart web
```
