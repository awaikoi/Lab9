import sqlite3

from flask import Blueprint, abort, redirect, render_template, request, url_for

import models
from .auth import get_current_user

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.before_request
def require_admin():
    user = get_current_user()
    if user is None:
        return redirect(url_for('auth.login', next=request.full_path))
    if user['role'] != 'admin':
        abort(403)



# ------------------------------------------------- замовлення та відгуки

@admin_bp.route('/')
def admin():
    return render_template('admin.html')


@admin_bp.route('/order/<int:order_id>')
def order_details(order_id):
    if models.get_order_details(order_id)[0] is None:
        abort(404)

    return render_template(
        'order_details.html',
        order_id=order_id,
    )


@admin_bp.route('/categories')
def categories():
    return render_template('admin_categories.html')


@admin_bp.route('/promocodes')
def promocodes():
    return render_template('admin_promocodes.html')


@admin_bp.route('/api-demo')
def api_demo():
    return render_template('api-demo.html')


# ------------------------------------------------------------- товари


@admin_bp.route('/products')
def products():
    return render_template('admin_products.html')


@admin_bp.route('/products/new')
def new_product():
    return render_template(
        'product_form.html',
        is_new=True,
        product_id=None,
    )


@admin_bp.route('/products/<int:product_id>/edit')
def edit_product(product_id):
    if models.get_product(product_id, include_inactive=True) is None:
        abort(404)

    return render_template(
        'product_form.html',
        is_new=False,
        product_id=product_id,
    )
