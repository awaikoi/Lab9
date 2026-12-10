from io import BytesIO

from flask import (
    Blueprint,
    abort,
    render_template,
    send_file,
)

import models

shop_bp = Blueprint('shop', __name__)


@shop_bp.route('/shop')
def shop():
    return render_template('shop.html')


@shop_bp.route('/cart')
def cart():
    return render_template('cart.html')


@shop_bp.route('/favorites')
def favorites():
    return render_template('favorites.html')


@shop_bp.route('/compare')
def compare():
    return render_template('compare.html')


@shop_bp.route('/product/<int:product_id>')
def product(product_id):
    item = models.get_product(product_id)
    if item is None:
        abort(404)

    media_url = models.get_primary_product_media_url(product_id)
    image_url = (
        media_url
        if media_url
        else (
            f'/products/{product_id}/image'
            if item['image_data']
            else (item['image'] or None)
        )
    )
    similar = []
    for row in models.get_similar_products(product_id):
        row_media_url = models.get_primary_product_media_url(row['id'])
        similar.append({
            **dict(row),
            'image_url': (
                row_media_url
                if row_media_url
                else f"/products/{row['id']}/image"
                if row['image_data']
                else (row['image'] or None)
            ),
            'final_price': models.effective_product_price(row),
        })
    return render_template(
        'product.html',
        product=item,
        image_url=image_url,
        final_price=models.effective_product_price(item),
        similar=similar,
    )


@shop_bp.route('/products/<int:product_id>/image')
def product_image(product_id):
    product = models.get_product(product_id)

    if product is None or not product['image_data']:
        abort(404)

    return send_file(
        BytesIO(product['image_data']),
        mimetype=product['image_mimetype'],
        max_age=3600,
    )