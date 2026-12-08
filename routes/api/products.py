import sqlite3
from io import BytesIO

from flask import jsonify, send_file, url_for

import models
from . import api_v1
from .errors import ApiError
from .helpers import product_filters_from_request, product_to_dict
from ..auth import admin_required, get_current_user
from .validation import get_json_body, validate_fields

from flask import request
from .helpers import read_uploaded_image

PRODUCT_RULES = {
    'name': {'type': str, 'required': True, 'max_len': 100},
    'price': {'type': (int, float), 'required': True, 'min': 0},
    'image': {'type': str, 'max_len': 500, 'allow_empty': True},
    'discount_percent': {'type': (int, float), 'min': 0, 'max': 100},
    'stock': {'type': int, 'min': 0},
    'category_id': {'type': int, 'nullable': True, 'min': 1},
    'is_active': {'type': bool},
}


def _get_or_404(product_id):
    row = models.get_product(product_id, include_inactive=True)
    if row is None:
        raise ApiError('Товар не знайдено', 404)
    return row


def _check_category(category_id):
    if category_id is not None and models.get_category(category_id) is None:
        raise ApiError('Помилка валідації', 400, {'category_id': 'Категорію не знайдено'})


def _save(product_id, v):
    models.update_product(
        product_id, v['name'], round(v['price'], 2), image=v['image'],
        discount_percent=v['discount_percent'], category_id=v['category_id'],
        stock=v['stock'],
    )


@api_v1.route('/products', methods=['GET'])
def list_products():
    """Список товарів
    ---
    tags: [Products]
    parameters:
      - {name: q, in: query, type: string, description: Пошук за назвою}
      - {name: category_id, in: query, type: integer}
      - {name: min_price, in: query, type: number}
      - {name: max_price, in: query, type: number}
      - {name: on_sale, in: query, type: boolean}
      - {name: sort, in: query, type: string, enum: [id, name, name_desc, price, price_desc, new]}
      - {name: include_inactive, in: query, type: boolean, default: false}
    responses:
      200:
        description: Масив товарів
        schema:
          type: array
          items: {$ref: '#/definitions/Product'}
      400:
        description: Некоректний параметр
        schema: {$ref: '#/definitions/Error'}
    """
    filters = product_filters_from_request()
    if filters['include_inactive']:
        user = get_current_user()
        if user is None or user['role'] != 'admin':
            raise ApiError('Недостатньо прав для перегляду неактивних товарів', 403)
    rows = models.get_products(**filters)
    products = [product_to_dict(r) for r in rows]
    if request.args.get('page') is not None or request.args.get('per_page') is not None:
        from .helpers import paginated, pagination_args
        page, per_page = pagination_args(default_per_page=12)
        return jsonify(paginated(products, page, per_page)), 200
    return jsonify(products), 200


@api_v1.route('/products/suggestions', methods=['GET'])
def product_suggestions():
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([]), 200
    rows = []
    for row in models.get_product_suggestions(query):
        item = {
            'id': row['id'],
            'name': row['name'],
            'price': row['price'],
            'discount_percent': row['discount_percent'],
            'image_url': (
                f"/products/{row['id']}/image"
                if row['image_data']
                else (row['image'] or None)
            ),
        }
        item['final_price'] = round(
            models.effective_product_price(row),
            2,
        )
        rows.append(item)
    return jsonify(rows), 200


@api_v1.route('/products/<int:product_id>', methods=['GET'])
def get_product(product_id):
    """Отримати товар за ID
    ---
    tags: [Products]
    parameters:
      - {name: product_id, in: path, type: integer, required: true}
    responses:
      200:
        description: Дані товару
        schema: {$ref: '#/definitions/Product'}
      404:
        description: Товар не знайдено
        schema: {$ref: '#/definitions/Error'}
    """
    row = models.get_product(product_id)
    if row is None:
        raise ApiError('Товар не знайдено', 404)
    return jsonify(product_to_dict(row)), 200


@api_v1.route('/products', methods=['POST'])
@admin_required
def create_product():
    """Створити товар
    ---
    tags: [Products]
    parameters:
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/ProductInput'}
    definitions:
      ProductInput:
        type: object
        required: [name, price]
        properties:
          name: {type: string, example: Смартфон XYZ}
          price: {type: number, example: 15999}
          image: {type: string}
          discount_percent: {type: number, example: 10}
          stock: {type: integer, example: 25}
          category_id: {type: integer}
          is_active: {type: boolean, default: true}
      Product:
        type: object
        properties:
          id: {type: integer}
          name: {type: string}
          price: {type: number}
          discount_percent: {type: number}
          stock: {type: integer}
          is_active: {type: boolean}
          final_price: {type: number}
          category_id: {type: integer}
          category_name: {type: string}
          image_url: {type: string}
    responses:
      201:
        description: Товар створено
        schema: {$ref: '#/definitions/Product'}
      400:
        description: Помилка валідації
        schema: {$ref: '#/definitions/Error'}
    """
    data = validate_fields(get_json_body(), PRODUCT_RULES)
    _check_category(data.get('category_id'))
    new_id = models.add_product(
        data['name'], round(data['price'], 2), image=data.get('image', ''),
        discount_percent=data.get('discount_percent', 0), category_id=data.get('category_id'),
        stock=data.get('stock', 0), is_active=data.get('is_active', True),
    )
    return (jsonify(product_to_dict(
        models.get_product(new_id, include_inactive=True)
    )), 201,
            {'Location': url_for('api_v1.get_product', product_id=new_id)})


@api_v1.route('/products/<int:product_id>', methods=['PUT'])
@admin_required
def replace_product(product_id):
    """Повністю оновити товар
    ---
    tags: [Products]
    parameters:
      - {name: product_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/ProductInput'}
    responses:
      200:
        description: Товар оновлено
        schema: {$ref: '#/definitions/Product'}
      400: {description: Помилка валідації, schema: {$ref: '#/definitions/Error'}}
      404: {description: Товар не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    row = _get_or_404(product_id)
    data = validate_fields(get_json_body(), PRODUCT_RULES)
    _check_category(data.get('category_id'))
    _save(product_id, {
        'name': data['name'], 'price': data['price'], 'image': data.get('image', ''),
        'discount_percent': data.get('discount_percent', 0), 'category_id': data.get('category_id'),
        'stock': data.get('stock', 0),
    })
    models.set_product_active(product_id, data.get('is_active', row['is_active']))
    return jsonify(product_to_dict(models.get_product(product_id, include_inactive=True))), 200


@api_v1.route('/products/<int:product_id>', methods=['PATCH'])
@admin_required
def patch_product(product_id):
    """Частково оновити товар (лише передані поля)
    ---
    tags: [Products]
    parameters:
      - {name: product_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema:
          type: object
          example: {price: 14999, discount_percent: 15}
    responses:
      200:
        description: Товар оновлено
        schema: {$ref: '#/definitions/Product'}
      400: {description: Помилка валідації, schema: {$ref: '#/definitions/Error'}}
      404: {description: Товар не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    row = _get_or_404(product_id)
    data = validate_fields(get_json_body(), PRODUCT_RULES, partial=True)
    if not data:
        raise ApiError('Передайте хоча б одне поле для оновлення', 400)
    _check_category(data.get('category_id'))
    current = {
        'name': row['name'], 'price': row['price'], 'image': row['image'] or '',
        'discount_percent': row['discount_percent'], 'category_id': row['category_id'],
        'stock': row['stock'],
    }
    _save(product_id, {**current, **data})
    if 'is_active' in data:
        models.set_product_active(product_id, data['is_active'])
    return jsonify(
        product_to_dict(models.get_product(product_id, include_inactive=True))
    ), 200


@api_v1.route('/products/<int:product_id>', methods=['DELETE'])
@admin_required
def delete_product(product_id):
    """М'яко видалити товар з каталогу
    ---
    tags: [Products]
    parameters:
      - {name: product_id, in: path, type: integer, required: true}
    responses:
      204: {description: Товар деактивовано}
      404: {description: Товар не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    _get_or_404(product_id)
    models.delete_product(product_id)
    return '', 204


@api_v1.route('/products/<int:product_id>/permanent', methods=['DELETE'])
@admin_required
def permanently_delete_product(product_id):
    """Остаточно видалити деактивований товар без історії замовлень
    ---
    tags: [Products]
    parameters:
      - {name: product_id, in: path, type: integer, required: true}
    responses:
      204: {description: Товар остаточно видалено}
      404: {description: Товар не знайдено, schema: {$ref: '#/definitions/Error'}}
      409: {description: Товар активний або використовується в замовленнях, schema: {$ref: '#/definitions/Error'}}
    """
    product = _get_or_404(product_id)
    if product['is_active']:
        raise ApiError(
            'Спочатку деактивуйте товар перед остаточним видаленням',
            409,
        )
    try:
        models.permanently_delete_product(product_id)
    except sqlite3.IntegrityError:
        raise ApiError(
            'Не можна остаточно видалити товар, який є в історії замовлень',
            409,
        )
    return '', 204


@api_v1.route(
    '/products/<int:product_id>/image',
    methods=['POST']
)
@admin_required
def upload_product_image(product_id):
    """Завантажити зображення товару
    ---
    tags: [Products]
    consumes:
      - multipart/form-data
    parameters:
      - name: product_id
        in: path
        type: integer
        required: true
      - name: image_file
        in: formData
        type: file
        required: true
    responses:
      200:
        description: Зображення завантажено
      400:
        description: Неправильний формат
      404:
        description: Товар не знайдено
      413:
        description: Файл завеликий
    """

    product = _get_or_404(product_id)

    uploaded = request.files.get('image_file')

    image_data, image_mimetype = read_uploaded_image(
        uploaded
    )

    models.update_product(
        product_id,
        product['name'],
        product['price'],
        image=product['image'] or '',
        image_data=image_data,
        image_mimetype=image_mimetype,
        discount_percent=product['discount_percent'],
        category_id=product['category_id'],
    )

    return jsonify(
        product_to_dict(models.get_product(product_id, include_inactive=True))
    ), 200


@api_v1.route(
    '/products/<int:product_id>/media',
    methods=['GET']
)
def list_product_media(product_id):
    if models.get_product(product_id) is None:
        raise ApiError('Товар не знайдено', 404)
    return jsonify([
        {
            'id': row['id'],
            'product_id': row['product_id'],
            'is_primary': bool(row['is_primary']),
            'position': row['position'],
            'url': f"/api/v1/product-media/{row['id']}",
            'created_at': row['created_at'],
        }
        for row in models.get_product_media(product_id)
    ]), 200


@api_v1.route(
    '/products/<int:product_id>/media',
    methods=['POST']
)
@admin_required
def upload_product_media(product_id):
    product = _get_or_404(product_id)
    uploaded = request.files.get('image_file')
    data, mimetype = read_uploaded_image(uploaded)
    media_id = models.add_product_media(product_id, data, mimetype)
    media = models.get_product_media_item(media_id)
    return jsonify({
        'id': media['id'],
        'product_id': product_id,
        'is_primary': bool(media['is_primary']),
        'position': media['position'],
        'url': f"/api/v1/product-media/{media['id']}",
        'created_at': media['created_at'],
    }), 201


@api_v1.route(
    '/product-media/<int:media_id>',
    methods=['GET']
)
def get_product_media(media_id):
    media = models.get_product_media_item(media_id)
    if media is None:
        raise ApiError('Зображення не знайдено', 404)
    return send_file(
        BytesIO(media['data']),
        mimetype=media['mimetype'],
        max_age=3600,
    )


@api_v1.route(
    '/product-media/<int:media_id>/primary',
    methods=['PATCH']
)
@admin_required
def set_primary_product_media(media_id):
    media = models.set_primary_product_media(media_id)
    if media is None:
        raise ApiError('Зображення не знайдено', 404)
    return jsonify({
        'id': media['id'],
        'product_id': media['product_id'],
        'is_primary': True,
        'position': media['position'],
        'url': f"/api/v1/product-media/{media['id']}",
    }), 200


@api_v1.route(
    '/product-media/<int:media_id>',
    methods=['DELETE']
)
@admin_required
def delete_product_media(media_id):
    media = models.delete_product_media(media_id)
    if media is None:
        raise ApiError('Зображення не знайдено', 404)
    return '', 204