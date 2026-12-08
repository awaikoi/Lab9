from flask import jsonify

import models
from . import api_v1
from .errors import ApiError
from .validation import get_json_body, validate_fields
from ..auth import admin_required, get_current_user

REVIEW_RULES = {
    'rating': {'type': int, 'required': True, 'min': 1, 'max': 5},
    'text': {'type': str, 'required': True, 'max_len': 2000},
}


@api_v1.route('/products/<int:product_id>/reviews', methods=['GET'])
def list_product_reviews(product_id):
    if models.get_product(product_id) is None:
        raise ApiError('Товар не знайдено', 404)

    user = get_current_user()
    purchased = bool(
        user and user['role'] == 'customer'
        and models.has_purchased_product(user['id'], product_id)
    )
    already_reviewed = bool(
        user and models.get_product_review_by_user(product_id, user['id'])
    )

    can_review = purchased and not already_reviewed
    reason = None
    if user is None:
        reason = 'Увійдіть, щоб залишити відгук.'
    elif user['role'] != 'customer':
        reason = 'Тільки покупці можуть залишати відгуки.'
    elif not purchased:
        reason = 'Відгук можна залишити лише після покупки товару.'
    elif already_reviewed:
        reason = 'Ви вже залишили відгук для цього товару.'

    return jsonify({
        **models.get_product_rating(product_id),
        'reviews': [dict(row) for row in models.get_product_reviews(product_id)],
        'can_review': can_review,
        'reason': reason,
    }), 200


@api_v1.route('/products/<int:product_id>/reviews', methods=['POST'])
def create_product_review(product_id):
    if models.get_product(product_id) is None:
        raise ApiError('Товар не знайдено', 404)

    user = get_current_user()
    if user is None:
        raise ApiError('Увійдіть, щоб залишити відгук.', 401)
    if user['role'] != 'customer':
        raise ApiError('Тільки покупці можуть залишати відгуки.', 403)
    if not models.has_purchased_product(user['id'], product_id):
        raise ApiError('Відгук можна залишити лише після покупки товару.', 403)
    if models.get_product_review_by_user(product_id, user['id']) is not None:
        raise ApiError('Ви вже залишили відгук для цього товару.', 409)

    data = validate_fields(get_json_body(), REVIEW_RULES)
    review_id = models.add_product_review(
        product_id,
        user['id'],
        data['rating'],
        data['text'],
    )
    return jsonify(dict(models.get_product_review(review_id))), 201


@api_v1.route('/product-reviews', methods=['GET'])
@admin_required
def list_all_product_reviews():
    return jsonify([dict(row) for row in models.get_all_product_reviews()]), 200


@api_v1.route('/product-reviews/<int:review_id>', methods=['DELETE'])
@admin_required
def delete_product_review(review_id):
    if models.get_product_review(review_id) is None:
        raise ApiError('Відгук не знайдено', 404)
    models.delete_product_review(review_id)
    return '', 204
