from flask import jsonify

import models
from ..auth import admin_required, get_current_user
from . import api_v2
from .errors import ApiError
from .helpers import (
    order_to_dict,
    paginated,
    pagination_args,
    product_filters_from_request,
    product_to_dict,
)


@api_v2.route('/health', methods=['GET'])
def health_v2():
    """Перевірка роботи API
    ---
    tags: [v2]
    responses:
      200:
        description: API працює
    """
    return jsonify({'status': 'ok', 'version': 2}), 200


@api_v2.route('/products', methods=['GET'])
def list_products_v2():
    """Список товарів з пагінацією (формат відрізняється від v1)
    ---
    tags: [v2]
    parameters:
      - {name: page, in: query, type: integer, default: 1}
      - {name: per_page, in: query, type: integer, default: 10}
      - {name: q, in: query, type: string}
      - {name: category_id, in: query, type: integer}
      - {name: min_price, in: query, type: number}
      - {name: max_price, in: query, type: number}
      - {name: on_sale, in: query, type: boolean}
      - {name: sort, in: query, type: string}
      - {name: include_inactive, in: query, type: boolean, default: false}
    responses:
      200:
        description: "Обгортка {data: [...], meta: {page, per_page, total, pages}}"
      400:
        description: Некоректний параметр
        schema: {$ref: '#/definitions/Error'}
    """
    page, per_page = pagination_args(default_per_page=12)
    filters = product_filters_from_request()
    if filters['include_inactive']:
        user = get_current_user()
        if user is None or user['role'] != 'admin':
            raise ApiError('Недостатньо прав для перегляду неактивних товарів', 403)
    rows = models.get_products(**filters)
    products = [product_to_dict(r) for r in rows]
    return jsonify(paginated(products, page, per_page)), 200


@api_v2.route('/orders', methods=['GET'])
@admin_required
def list_orders_v2():
    """Список замовлень з пагінацією."""
    from flask import request

    page, per_page = pagination_args(default_per_page=12)
    status = request.args.get('status')
    if status and status not in models.ORDER_STATUSES:
        raise ApiError('Невідомий статус', 400, {'allowed': models.ORDER_STATUSES})
    rows = [
        order_to_dict(r) for r in models.get_orders()
        if not status or r['status'] == status
    ]
    return jsonify(paginated(rows, page, per_page)), 200


@api_v2.route('/categories', methods=['GET'])
def list_categories_v2():
    """Дерево категорій (з полем level)
    ---
    tags: [v2]
    responses:
      200:
        description: "{data: [...]}, відсортовано як дерево"
    """
    return jsonify({'data': models.get_category_tree()}), 200
