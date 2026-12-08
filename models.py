import sqlite3
from datetime import datetime, timedelta

from flask import current_app, g
from werkzeug.security import generate_password_hash

ORDER_STATUSES = ['Нове', 'В обробці', 'Відправлено', 'Доставлено', 'Скасовано']
CANCELLED_STATUS = 'Скасовано'

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES categories(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS products (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    price         REAL NOT NULL CHECK (price >= 0),
    image         TEXT,
    image_data    BLOB,
    image_mimetype TEXT,
    discount_percent REAL NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 100),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name TEXT NOT NULL,
    address TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'admin')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT NOT NULL,
    address     TEXT NOT NULL,
    total_price REAL NOT NULL,
    status      TEXT NOT NULL,
    date        TEXT NOT NULL,
    subtotal    REAL NOT NULL DEFAULT 0,
    discount_amount REAL NOT NULL DEFAULT 0,
    promo_code  TEXT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS promocodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    discount_percent REAL NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 100),
    discount_amount REAL NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    min_order REAL NOT NULL DEFAULT 0 CHECK (min_order >= 0),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    expires_at TEXT,
    max_uses INTEGER CHECK (max_uses IS NULL OR max_uses > 0),
    max_uses_per_email INTEGER CHECK (max_uses_per_email IS NULL OR max_uses_per_email > 0)
);

-- Проміжна таблиця зв'язку «багато-до-багатьох» між замовленнями й товарами.
-- unit_price зберігає ціну на момент замовлення: якщо ціну товару потім
-- змінять, історія замовлень залишиться правильною.
CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders (id)   ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS product_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE(product_id, user_id)
);

CREATE TABLE IF NOT EXISTS product_media (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    data BLOB NOT NULL,
    mimetype TEXT NOT NULL,
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

"""


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
        g.db.execute('PRAGMA journal_mode = WAL')
        g.db.execute('PRAGMA synchronous = NORMAL')
        g.db.execute('PRAGMA busy_timeout = 5000')
        g.db.execute('PRAGMA cache_size = -16000')
    return g.db


def close_db(exception=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def get_user_by_id(user_id):
    return get_db().execute(
        'SELECT id, email, name, address, role, created_at FROM users WHERE id = ?',
        (user_id,),
    ).fetchone()


def get_user_by_email(email):
    return get_db().execute(
        'SELECT * FROM users WHERE email = ? COLLATE NOCASE',
        (email.strip(),),
    ).fetchone()


def add_user(email, name, address, password_hash):
    with get_db() as db:
        cursor = db.execute(
            'INSERT INTO users (email, name, address, password_hash, role, created_at) '
            "VALUES (?, ?, ?, ?, 'customer', ?)",
            (email.strip().lower(), name.strip(), address.strip(), password_hash, now()),
        )
        return cursor.lastrowid


def update_user_profile(user_id, name, address):
    with get_db() as db:
        db.execute(
            'UPDATE users SET name = ?, address = ? WHERE id = ?',
            (name.strip(), address.strip(), user_id),
        )


def get_user_orders(user_id):
    return get_db().execute(
        'SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC',
        (user_id,),
    ).fetchall()


def get_user_order_details(user_id, order_id):
    db = get_db()
    order = db.execute(
        'SELECT * FROM orders WHERE id = ? AND user_id = ?',
        (order_id, user_id),
    ).fetchone()
    if order is None:
        return None, []

    return order, _get_order_items(db, order_id)


def init_db():
    db = get_db()
    db.executescript(SCHEMA)

    # Безпечна міграція для вже наявної бази: старі URL у image залишаються.
    columns = {row['name'] for row in db.execute('PRAGMA table_info(products)')}
    if 'image_data' not in columns:
        db.execute('ALTER TABLE products ADD COLUMN image_data BLOB')
    if 'image_mimetype' not in columns:
        db.execute('ALTER TABLE products ADD COLUMN image_mimetype TEXT')
    product_columns = {row['name'] for row in db.execute('PRAGMA table_info(products)')}
    if 'discount_percent' not in product_columns:
        db.execute('ALTER TABLE products ADD COLUMN discount_percent REAL NOT NULL DEFAULT 0')
    if 'category_id' not in product_columns:
        db.execute('ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL')
    if 'stock' not in product_columns:
        db.execute('ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0)')
    if 'is_active' not in product_columns:
        db.execute(
            'ALTER TABLE products ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1 '
            'CHECK (is_active IN (0, 1))'
        )

    order_columns = {row['name'] for row in db.execute('PRAGMA table_info(orders)')}
    if 'subtotal' not in order_columns:
        db.execute('ALTER TABLE orders ADD COLUMN subtotal REAL NOT NULL DEFAULT 0')
    if 'discount_amount' not in order_columns:
        db.execute('ALTER TABLE orders ADD COLUMN discount_amount REAL NOT NULL DEFAULT 0')
    if 'promo_code' not in order_columns:
        db.execute('ALTER TABLE orders ADD COLUMN promo_code TEXT')
    if 'user_id' not in order_columns:
        db.execute(
            'ALTER TABLE orders ADD COLUMN user_id INTEGER '
            'REFERENCES users(id) ON DELETE SET NULL'
        )

    promo_columns = {row['name'] for row in db.execute('PRAGMA table_info(promocodes)')}
    if 'max_uses' not in promo_columns:
        db.execute(
            'ALTER TABLE promocodes ADD COLUMN max_uses INTEGER '
            'CHECK (max_uses IS NULL OR max_uses > 0)'
        )
    if 'max_uses_per_email' not in promo_columns:
        db.execute(
            'ALTER TABLE promocodes ADD COLUMN max_uses_per_email INTEGER '
            'CHECK (max_uses_per_email IS NULL OR max_uses_per_email > 0)'
        )

    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_products_active_category '
        'ON products(is_active, category_id)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_orders_status_date ON orders(status, date)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_product_reviews_product '
        'ON product_reviews(product_id)'
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_product_media_product '
        'ON product_media(product_id, is_primary, position)'
    )

    admin_email = current_app.config.get('ADMIN_EMAIL')
    admin_password = current_app.config.get('ADMIN_PASSWORD')
    if bool(admin_email) != bool(admin_password):
        raise RuntimeError('Для створення адміна задайте обидва параметри ADMIN_EMAIL та ADMIN_PASSWORD.')
    if admin_email and admin_password:
        admin_email = admin_email.strip().lower()
        if len(admin_password) < 12:
            raise RuntimeError('ADMIN_PASSWORD має містити щонайменше 12 символів.')
        db.execute(
            'INSERT INTO users (email, name, password_hash, role, created_at) '
            "VALUES (?, 'Адміністратор', ?, 'admin', ?) "
            'ON CONFLICT(email) DO UPDATE SET password_hash = excluded.password_hash, role = excluded.role',
            (admin_email, generate_password_hash(admin_password), now()),
        )
    db.commit()



def add_feedback(name, email, message):
    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO feedback (name, email, message, created_at) VALUES (?, ?, ?, ?)',
            (name, email, message, now()),
        )
        return cur.lastrowid


def get_feedback():
    return get_db().execute('SELECT * FROM feedback ORDER BY id DESC').fetchall()


def delete_feedback(feedback_id):
    db = get_db()
    with db:
        db.execute('DELETE FROM feedback WHERE id = ?', (feedback_id,))


def get_product_reviews(product_id):
    return get_db().execute(
        'SELECT r.id, r.product_id, r.rating, r.text, r.created_at, '
        'u.name AS author_name '
        'FROM product_reviews r JOIN users u ON u.id = r.user_id '
        'WHERE r.product_id = ? ORDER BY r.id DESC',
        (product_id,),
    ).fetchall()


def get_product_rating(product_id):
    row = get_db().execute(
        'SELECT COUNT(*) AS count, COALESCE(AVG(rating), 0) AS average '
        'FROM product_reviews WHERE product_id = ?',
        (product_id,),
    ).fetchone()
    return {'count': row['count'], 'average': round(float(row['average']), 1)}


def has_purchased_product(user_id, product_id):
    row = get_db().execute(
        'SELECT 1 FROM order_items oi '
        'JOIN orders o ON o.id = oi.order_id '
        'WHERE o.user_id = ? AND oi.product_id = ? '
        'AND o.status != ? LIMIT 1',
        (user_id, product_id, CANCELLED_STATUS),
    ).fetchone()
    return row is not None


def get_product_review_by_user(product_id, user_id):
    return get_db().execute(
        'SELECT * FROM product_reviews WHERE product_id = ? AND user_id = ?',
        (product_id, user_id),
    ).fetchone()


def add_product_review(product_id, user_id, rating, text):
    db = get_db()
    with db:
        cursor = db.execute(
            'INSERT INTO product_reviews (product_id, user_id, rating, text, created_at) '
            'VALUES (?, ?, ?, ?, ?)',
            (product_id, user_id, rating, text.strip(), now()),
        )
        return cursor.lastrowid


def get_product_review(review_id):
    return get_db().execute(
        'SELECT r.*, u.name AS author_name, p.name AS product_name '
        'FROM product_reviews r '
        'JOIN users u ON u.id = r.user_id '
        'JOIN products p ON p.id = r.product_id '
        'WHERE r.id = ?',
        (review_id,),
    ).fetchone()


def get_all_product_reviews():
    return get_db().execute(
        'SELECT r.*, u.name AS author_name, p.name AS product_name '
        'FROM product_reviews r '
        'JOIN users u ON u.id = r.user_id '
        'JOIN products p ON p.id = r.product_id '
        'ORDER BY r.id DESC',
    ).fetchall()


def delete_product_review(review_id):
    db = get_db()
    with db:
        db.execute('DELETE FROM product_reviews WHERE id = ?', (review_id,))



def get_products(search='', category_id=None, min_price=None, max_price=None,
                 on_sale=False, sort='id', include_inactive=False):
    """Пошук і фільтрація товарів, включно з вкладеними категоріями."""
    db = get_db()
    clauses = [] if include_inactive else ['p.is_active = 1']
    params = []
    if search:
        clauses.append('p.name LIKE ?')
        params.append(f'%{search}%')
    if category_id:
        category_ids = get_category_descendant_ids(int(category_id))
        placeholders = ','.join('?' * len(category_ids))
        clauses.append(f'p.category_id IN ({placeholders})')
        params.extend(category_ids)
    if min_price is not None:
        clauses.append('p.price >= ?')
        params.append(min_price)
    if max_price is not None:
        clauses.append('p.price <= ?')
        params.append(max_price)
    if on_sale:
        clauses.append('COALESCE(p.discount_percent, 0) > 0')

    order_by = {
        'name': 'p.name COLLATE NOCASE',
        'name_desc': 'p.name COLLATE NOCASE DESC',
        'price': 'p.price',
        'price_desc': 'p.price DESC',
        'new': 'p.id DESC',
    }.get(sort, 'p.id')
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ''
    return db.execute(
        'SELECT p.*, c.name AS category_name '
        'FROM products p LEFT JOIN categories c ON c.id = p.category_id'
        f'{where} ORDER BY {order_by}',
        params,
    ).fetchall()


def get_product(product_id, include_inactive=False):
    query = 'SELECT * FROM products WHERE id = ?'
    if not include_inactive:
        query += ' AND is_active = 1'
    return get_db().execute(query, (product_id,)).fetchone()


def get_product_media(product_id):
    return get_db().execute(
        'SELECT id, product_id, mimetype, is_primary, position, created_at '
        'FROM product_media WHERE product_id = ? '
        'ORDER BY is_primary DESC, position ASC, id ASC',
        (product_id,),
    ).fetchall()


def get_primary_product_media_url(product_id):
    media = get_db().execute(
        'SELECT id FROM product_media '
        'WHERE product_id = ? '
        'ORDER BY is_primary DESC, position ASC, id ASC LIMIT 1',
        (product_id,),
    ).fetchone()
    return f"/api/v1/product-media/{media['id']}" if media else None


def add_product_media(product_id, data, mimetype):
    db = get_db()
    with db:
        position = db.execute(
            'SELECT COALESCE(MAX(position), -1) + 1 AS next_position '
            'FROM product_media WHERE product_id = ?',
            (product_id,),
        ).fetchone()['next_position']
        has_primary = db.execute(
            'SELECT 1 FROM product_media '
            'WHERE product_id = ? AND is_primary = 1',
            (product_id,),
        ).fetchone()
        cursor = db.execute(
            'INSERT INTO product_media '
            '(product_id, data, mimetype, is_primary, position, created_at) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            (
                product_id,
                data,
                mimetype,
                0 if has_primary else 1,
                position,
                now(),
            ),
        )
        return cursor.lastrowid


def get_product_media_item(media_id):
    return get_db().execute(
        'SELECT * FROM product_media WHERE id = ?',
        (media_id,),
    ).fetchone()


def set_primary_product_media(media_id):
    db = get_db()
    media = get_product_media_item(media_id)
    if media is None:
        return None
    with db:
        db.execute(
            'UPDATE product_media SET is_primary = 0 '
            'WHERE product_id = ?',
            (media['product_id'],),
        )
        db.execute(
            'UPDATE product_media SET is_primary = 1 WHERE id = ?',
            (media_id,),
        )
    return get_product_media_item(media_id)


def delete_product_media(media_id):
    db = get_db()
    media = get_product_media_item(media_id)
    if media is None:
        return None
    with db:
        db.execute('DELETE FROM product_media WHERE id = ?', (media_id,))
        if media['is_primary']:
            replacement = db.execute(
                'SELECT id FROM product_media '
                'WHERE product_id = ? '
                'ORDER BY position ASC, id ASC LIMIT 1',
                (media['product_id'],),
            ).fetchone()
            if replacement:
                db.execute(
                    'UPDATE product_media SET is_primary = 1 WHERE id = ?',
                    (replacement['id'],),
                )
    return media


def get_product_suggestions(query, limit=7):
    query = query.strip()
    if not query:
        return []
    needle = query.casefold()
    rows = get_db().execute(
        'SELECT p.id, p.name, p.price, p.discount_percent, p.image, p.image_data '
        'FROM products p '
        'WHERE p.is_active = 1 '
        'ORDER BY p.name COLLATE NOCASE ASC',
    ).fetchall()
    matches = [
        row for row in rows
        if needle in row['name'].casefold()
    ]
    return matches[:limit]


def get_similar_products(product_id, limit=4):
    product = get_product(product_id)
    if product is None:
        return []

    db = get_db()
    where_category = []
    params = [product_id]
    if product['category_id'] is not None:
        category_ids = get_category_descendant_ids(product['category_id'])
        placeholders = ','.join('?' * len(category_ids))
        where_category = [
            f'p.category_id IN ({placeholders})',
        ]
        params.extend(category_ids)

    if where_category:
        rows = db.execute(
            'SELECT p.*, c.name AS category_name '
            'FROM products p LEFT JOIN categories c ON c.id = p.category_id '
            f"WHERE p.is_active = 1 AND p.id != ? AND {' AND '.join(where_category)} "
            'ORDER BY p.id DESC LIMIT ?',
            (*params, limit),
        ).fetchall()
        if rows:
            return rows
    else:
        rows = []

    fallback = db.execute(
        'SELECT p.*, c.name AS category_name '
        'FROM products p LEFT JOIN categories c ON c.id = p.category_id '
        'WHERE p.is_active = 1 AND p.id != ? '
        'ORDER BY p.id DESC LIMIT ?',
        (product_id, limit),
    ).fetchall()

    combined = list(rows)
    seen = {row['id'] for row in combined}
    for row in fallback:
        if row['id'] not in seen:
            combined.append(row)
            seen.add(row['id'])
        if len(combined) >= limit:
            break
    return combined[:limit]


def get_products_by_ids(ids):
    ids = list(ids)
    if not ids:
        return []
    placeholders = ','.join('?' * len(ids))
    return get_db().execute(
        f'SELECT * FROM products WHERE id IN ({placeholders}) AND is_active = 1 ORDER BY id',
        ids,
    ).fetchall()


def add_product(name, price, image='', image_data=None, image_mimetype=None,
                discount_percent=0, category_id=None, stock=0, is_active=True):
    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO products (name, price, image, image_data, image_mimetype, discount_percent, category_id, stock, is_active) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                name, price, image, image_data, image_mimetype,
                discount_percent, category_id, stock, int(is_active),
            ),
        )
        return cur.lastrowid


def update_product(product_id, name, price, image='', image_data=None, image_mimetype=None,
                   discount_percent=0, category_id=None, stock=None):
    db = get_db()
    with db:
        if image_data is None:
            # Якщо новий файл не вибрали, залишаємо попереднє зображення.
            if stock is None:
                db.execute(
                    'UPDATE products SET name = ?, price = ?, image = ?, discount_percent = ?, category_id = ? WHERE id = ?',
                    (name, price, image, discount_percent, category_id, product_id),
                )
            else:
                db.execute(
                    'UPDATE products SET name = ?, price = ?, image = ?, discount_percent = ?, category_id = ?, stock = ? WHERE id = ?',
                    (name, price, image, discount_percent, category_id, stock, product_id),
                )
        else:
            if stock is None:
                db.execute(
                    'UPDATE products SET name = ?, price = ?, image = ?, '
                    'image_data = ?, image_mimetype = ?, discount_percent = ?, category_id = ? WHERE id = ?',
                    (name, price, image, image_data, image_mimetype, discount_percent, category_id, product_id),
                )
            else:
                db.execute(
                    'UPDATE products SET name = ?, price = ?, image = ?, '
                    'image_data = ?, image_mimetype = ?, discount_percent = ?, category_id = ?, stock = ? WHERE id = ?',
                    (name, price, image, image_data, image_mimetype, discount_percent, category_id, stock, product_id),
                )


def delete_product(product_id):
    db = get_db()
    with db:
        db.execute('UPDATE products SET is_active = 0 WHERE id = ?', (product_id,))


def permanently_delete_product(product_id):
    db = get_db()
    with db:
        db.execute('DELETE FROM products WHERE id = ?', (product_id,))


def set_product_active(product_id, is_active):
    db = get_db()
    with db:
        db.execute(
            'UPDATE products SET is_active = ? WHERE id = ?',
            (int(is_active), product_id),
        )


def get_categories():
    return get_db().execute(
        'SELECT c.*, p.name AS parent_name '
        'FROM categories c LEFT JOIN categories p ON p.id = c.parent_id '
        'ORDER BY c.name COLLATE NOCASE'
    ).fetchall()


def get_category(category_id):
    return get_db().execute('SELECT * FROM categories WHERE id = ?', (category_id,)).fetchone()


def get_category_descendant_ids(category_id):
    categories = get_categories()
    children = {}
    for category in categories:
        children.setdefault(category['parent_id'], []).append(category['id'])
    result = []
    stack = [category_id]
    while stack:
        current = stack.pop()
        if current not in result:
            result.append(current)
            stack.extend(children.get(current, []))
    return result


def get_category_tree():
    categories = get_categories()
    by_parent = {}
    for category in categories:
        by_parent.setdefault(category['parent_id'], []).append(dict(category))
    result = []

    def visit(parent_id, level):
        for category in by_parent.get(parent_id, []):
            category['level'] = level
            result.append(category)
            visit(category['id'], level + 1)

    visit(None, 0)
    return result


def add_category(name, parent_id=None):
    db = get_db()
    name = name.strip()
    if not name:
        raise ValueError('Вкажіть назву категорії.')
    if parent_id:
        parent = get_category(parent_id)
        if parent is None:
            raise ValueError('Батьківську категорію не знайдено.')
    with db:
        cur = db.execute(
            'INSERT INTO categories (name, parent_id) VALUES (?, ?)',
            (name, parent_id),
        )
        return cur.lastrowid


def update_category(category_id, name, parent_id=None):
    name = name.strip()
    if not name:
        raise ValueError('Вкажіть назву категорії.')
    if parent_id:
        if int(parent_id) == int(category_id):
            raise ValueError('Категорія не може бути власним батьком.')
        if int(parent_id) in get_category_descendant_ids(category_id):
            raise ValueError('Неможливо створити циклічне вкладення.')
    db = get_db()
    with db:
        db.execute(
            'UPDATE categories SET name = ?, parent_id = ? WHERE id = ?',
            (name, parent_id, category_id),
        )


def delete_category(category_id):
    with get_db() as db:
        db.execute('DELETE FROM categories WHERE id = ?', (category_id,))


def effective_product_price(product):
    discount = max(0, min(float(product['discount_percent'] or 0), 100))
    return round(float(product['price']) * (1 - discount / 100), 2)


# Скільки разів промокод уже використано: рахуємо замовлення з цим кодом, крім скасованих.
# Окремого лічильника немає, тому скасування чи видалення замовлення само повертає використання.
_USED_COUNT_SQL = (
    '(SELECT COUNT(*) FROM orders o '
    'WHERE upper(o.promo_code) = upper(p.code) AND o.status != ?) AS used_count'
)


def get_promocodes():
    return get_db().execute(
        f'SELECT p.*, {_USED_COUNT_SQL} FROM promocodes p ORDER BY p.id DESC',
        (CANCELLED_STATUS,),
    ).fetchall()


def get_promocode(code):
    return get_db().execute(
        f'SELECT p.*, {_USED_COUNT_SQL} FROM promocodes p WHERE upper(p.code) = upper(?)',
        (CANCELLED_STATUS, code.strip()),
    ).fetchone()


def count_promocode_uses_by_email(code, email):
    """Скільки не скасованих замовлень із цим промокодом оформлено на цей email."""
    return get_db().execute(
        'SELECT COUNT(*) FROM orders '
        'WHERE upper(promo_code) = upper(?) AND lower(email) = lower(?) AND status != ?',
        (code.strip(), email.strip(), CANCELLED_STATUS),
    ).fetchone()[0]


def _check_limit(name, value):
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
        raise ValueError(f'{name} має бути цілим числом від 1 або порожнім (без ліміту).')


def add_promocode(code, discount_percent=0, discount_amount=0, min_order=0, active=True,
                  expires_at=None, max_uses=None, max_uses_per_email=None):
    code = code.strip().upper()
    if not code:
        raise ValueError('Вкажіть промокод.')
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError('Відсоткова знижка має бути від 0 до 100.')
    if discount_amount < 0:
        raise ValueError('Фіксована знижка не може бути відʼємною.')
    _check_limit('Загальний ліміт використань', max_uses)
    _check_limit('Ліміт на один email', max_uses_per_email)
    db = get_db()
    with db:
        cur = db.execute(
            'INSERT INTO promocodes (code, discount_percent, discount_amount, min_order, active, '
            'expires_at, max_uses, max_uses_per_email) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (code, discount_percent, discount_amount, min_order, 1 if active else 0,
             expires_at, max_uses, max_uses_per_email),
        )
        return cur.lastrowid


def update_promocode(promo_id, code, discount_percent=0, discount_amount=0, min_order=0, active=True,
                     expires_at=None, max_uses=None, max_uses_per_email=None):
    code = code.strip().upper()
    if not code:
        raise ValueError('Вкажіть промокод.')
    _check_limit('Загальний ліміт використань', max_uses)
    _check_limit('Ліміт на один email', max_uses_per_email)
    db = get_db()
    with db:
        db.execute(
            'UPDATE promocodes SET code=?, discount_percent=?, discount_amount=?, min_order=?, '
            'active=?, expires_at=?, max_uses=?, max_uses_per_email=? WHERE id=?',
            (code, discount_percent, discount_amount, min_order, 1 if active else 0,
             expires_at, max_uses, max_uses_per_email, promo_id),
        )


def delete_promocode(promo_id):
    with get_db() as db:
        db.execute('DELETE FROM promocodes WHERE id = ?', (promo_id,))


def _promo_field(promo, name):
    """Значення поля промокоду або None, якщо поля немає (працює і з sqlite3.Row, і зі словником)."""
    return promo[name] if name in promo.keys() else None


def validate_promocode(code, subtotal, email=None):
    """Перевіряє промокод. email потрібен для ліміту «на одного покупця»;
    без нього ця перевірка пропускається (наприклад, на сторінці кошика до введення email)."""
    promo = get_promocode(code)
    if promo is None:
        return None, 'Промокод не знайдено.'
    if not promo['active']:
        return None, 'Цей промокод неактивний.'
    if promo['expires_at'] and promo['expires_at'] < now()[:10]:
        return None, 'Термін дії промокоду завершено.'

    max_uses = _promo_field(promo, 'max_uses')
    if max_uses is not None and (_promo_field(promo, 'used_count') or 0) >= max_uses:
        return None, 'Ліміт використань цього промокоду вичерпано.'

    per_email = _promo_field(promo, 'max_uses_per_email')
    if per_email is not None and email and count_promocode_uses_by_email(promo['code'], email) >= per_email:
        return None, 'Ви вже використали цей промокод максимально дозволену кількість разів.'

    if subtotal < promo['min_order']:
        return None, f'Мінімальна сума замовлення для цього промокоду: {promo["min_order"]:.2f} грн.'
    return promo, None


def calculate_promocode_discount(promo, subtotal):
    percent_discount = round(subtotal * float(promo['discount_percent']) / 100, 2)
    fixed_discount = float(promo['discount_amount'])
    # Найбільша оголошена знижка застосовується як єдина знижка.
    return round(min(subtotal, max(percent_discount, fixed_discount)), 2)


# Короткі псевдоніми для сумісності з іншими частинами застосунку.
get_promos = get_promocodes
get_promo = get_promocode
add_promo = add_promocode
delete_promo = delete_promocode


def create_order(email, address, cart, promo_code=None, user_id=None):
    db = get_db()
    with db:
        db.execute('BEGIN IMMEDIATE')
        products = get_products_by_ids(cart.keys())
        if not products:
            raise ValueError('Кошик порожній')

        subtotal = round(sum(effective_product_price(p) * cart[p['id']] for p in products), 2)
        promo = None
        promo_discount = 0
        if promo_code:
            # Перевірка лімітів і вставка замовлення — в одній транзакції (BEGIN IMMEDIATE вище),
            # тому два одночасні замовлення не зможуть обійти ліміт.
            promo, error = validate_promocode(promo_code, subtotal, email=email)
            if error:
                raise ValueError(error)
            promo_discount = calculate_promocode_discount(promo, subtotal)
        total = round(max(0, subtotal - promo_discount), 2)

        for product in products:
            quantity = cart[product['id']]
            updated = db.execute(
                'UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?',
                (quantity, product['id'], quantity),
            )
            if updated.rowcount != 1:
                raise ValueError(
                    f'Недостатньо товару «{product["name"]}» у наявності. '
                    f'Залишок: {product["stock"]}.'
                )

        cur = db.execute(
            'INSERT INTO orders (email, address, total_price, status, date, subtotal, discount_amount, '
            'promo_code, user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (email, address, total, ORDER_STATUSES[0], now(), subtotal, promo_discount,
             promo['code'] if promo else None, user_id),
        )
        order_id = cur.lastrowid
        db.executemany(
            'INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)',
            [(order_id, p['id'], cart[p['id']], effective_product_price(p)) for p in products],
        )
    return order_id


def get_orders():
    return get_db().execute('SELECT * FROM orders ORDER BY id DESC').fetchall()


def get_admin_analytics():
    db = get_db()
    today = datetime.now().date()

    totals = db.execute(
        'SELECT COUNT(*) AS order_count, '
        'COALESCE(SUM(total_price), 0) AS revenue, '
        'COALESCE(AVG(total_price), 0) AS average '
        'FROM orders WHERE status != ?',
        (CANCELLED_STATUS,),
    ).fetchone()

    sold = db.execute(
        'SELECT COALESCE(SUM(oi.quantity), 0) AS sold_items '
        'FROM order_items oi JOIN orders o ON o.id = oi.order_id '
        'WHERE o.status != ?',
        (CANCELLED_STATUS,),
    ).fetchone()

    feedback_count = db.execute(
        'SELECT COUNT(*) AS count FROM feedback'
    ).fetchone()['count']

    popular = db.execute(
        'SELECT p.id, p.name, SUM(oi.quantity) AS quantity, '
        'SUM(oi.quantity * oi.unit_price) AS revenue '
        'FROM order_items oi '
        'JOIN products p ON p.id = oi.product_id '
        'JOIN orders o ON o.id = oi.order_id '
        'WHERE o.status != ? '
        'GROUP BY p.id, p.name '
        'ORDER BY quantity DESC, revenue DESC '
        'LIMIT 5',
        (CANCELLED_STATUS,),
    ).fetchall()

    period_sales = {}
    for period, days in [('day', 1), ('week', 7), ('month', 30)]:
        start = (today - timedelta(days=days - 1)).strftime('%Y-%m-%d')
        row = db.execute(
            'SELECT COALESCE(SUM(total_price), 0) AS revenue, '
            'COUNT(*) AS order_count '
            'FROM orders WHERE status != ? AND substr(date, 1, 10) >= ?',
            (CANCELLED_STATUS, start),
        ).fetchone()
        period_sales[period] = {
            'revenue': round(float(row['revenue']), 2),
            'order_count': row['order_count'],
        }

    revenue_by_day = {}
    chart_rows = db.execute(
        'SELECT substr(date, 1, 10) AS sale_date, '
        'SUM(total_price) AS revenue '
        'FROM orders WHERE status != ? '
        'AND substr(date, 1, 10) >= ? '
        'GROUP BY substr(date, 1, 10) '
        'ORDER BY sale_date',
        (CANCELLED_STATUS, (today - timedelta(days=29)).strftime('%Y-%m-%d')),
    ).fetchall()
    revenue_by_day.update({
        row['sale_date']: round(float(row['revenue']), 2)
        for row in chart_rows
    })

    chart = []
    for offset in range(29, -1, -1):
        date = (today - timedelta(days=offset)).strftime('%Y-%m-%d')
        chart.append({'date': date, 'revenue': revenue_by_day.get(date, 0)})

    return {
        'order_count': totals['order_count'],
        'feedback_count': feedback_count,
        'revenue': round(float(totals['revenue']), 2),
        'average_order': round(float(totals['average']), 2),
        'sold_items': sold['sold_items'],
        'period_sales': period_sales,
        'popular_products': [
            {
                'id': row['id'],
                'name': row['name'],
                'quantity': row['quantity'],
                'revenue': round(float(row['revenue']), 2),
            }
            for row in popular
        ],
        'revenue_chart': chart,
    }


def get_order_details(order_id):
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
    return order, _get_order_items(db, order_id)


def _get_order_items(db, order_id):
    items = db.execute(
        'SELECT p.name, oi.quantity, oi.unit_price, '
        "CASE WHEN p.image_data IS NOT NULL AND length(p.image_data) > 0 "
        "THEN '/products/' || p.id || '/image' "
        "WHEN p.image IS NOT NULL AND p.image != '' THEN p.image ELSE NULL END AS image_url "
        'FROM order_items oi JOIN products p ON oi.product_id = p.id '
        'WHERE oi.order_id = ? ORDER BY oi.id',
        (order_id,),
    ).fetchall()
    return items


def update_order_status(order_id, status):
    if status not in ORDER_STATUSES:
        raise ValueError(f'Невідомий статус: {status}')
    db = get_db()
    with db:
        db.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))


def delete_order(order_id):
    db = get_db()
    with db:
        db.execute('DELETE FROM orders WHERE id = ?', (order_id,))
