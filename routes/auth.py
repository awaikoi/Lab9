import hmac
import re
import secrets
import sqlite3
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import models

auth_bp = Blueprint('auth', __name__)
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def get_current_user():
    if hasattr(g, 'current_user'):
        return g.current_user

    user_id = session.get('user_id')
    user = models.get_user_by_id(user_id) if user_id else None
    if user_id and user is None:
        session.clear()
    g.current_user = user
    return user


def csrf_token():
    token = session.get('_csrf_token')
    if token is None:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


def _validate_csrf():
    token = request.form.get('csrf_token', '')
    expected = session.get('_csrf_token', '')
    if not token or not expected or not hmac.compare_digest(token, expected):
        abort(400, description='Недійсний CSRF-токен. Оновіть сторінку та спробуйте ще раз.')


def _safe_next(target):
    if not target:
        return None
    parsed = urlparse(target)
    if (
        parsed.scheme
        or parsed.netloc
        or not target.startswith('/')
        or target.startswith('//')
        or '\\' in target
    ):
        return None
    return target


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        from .api.errors import ApiError

        user = get_current_user()
        if user is None:
            raise ApiError('Потрібно увійти як адміністратор', 401)
        if user['role'] != 'admin':
            raise ApiError('Недостатньо прав для цієї дії', 403)
        return view(*args, **kwargs)

    return wrapped


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    target = _safe_next(request.values.get('next'))
    if get_current_user():
        return redirect(target or url_for('auth.profile'))

    if request.method == 'POST':
        _validate_csrf()
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        address = request.form.get('address', '').strip()
        password = request.form.get('password', '')
        errors = {}
        if not name or len(name) > 100:
            errors['name'] = "Ім'я має містити від 1 до 100 символів."
        if len(email) > 254 or not EMAIL_RE.fullmatch(email):
            errors['email'] = 'Вкажіть коректний email.'
        if len(address) > 300:
            errors['address'] = 'Адреса має містити не більше 300 символів.'
        if len(password) < 8 or len(password) > 128:
            errors['password'] = 'Пароль має містити від 8 до 128 символів.'

        if errors:
            for message in errors.values():
                flash(message, 'error')
            return render_template(
                'register.html', form=request.form, next_url=target
            ), 400

        try:
            user_id = models.add_user(
                email, name, address, generate_password_hash(password)
            )
        except sqlite3.IntegrityError:
            flash('Обліковий запис із таким email вже існує.', 'error')
            return render_template(
                'register.html', form=request.form, next_url=target
            ), 409

        session.clear()
        session['user_id'] = user_id
        flash('Обліковий запис створено. Вітаємо!', 'success')
        return redirect(target or url_for('auth.profile'))

    return render_template('register.html', form={}, next_url=target)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    target = _safe_next(request.values.get('next'))
    if get_current_user():
        return redirect(target or url_for('auth.profile'))

    if request.method == 'POST':
        _validate_csrf()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = models.get_user_by_email(email) if EMAIL_RE.fullmatch(email) else None
        if user is None or not check_password_hash(user['password_hash'], password):
            flash('Неправильний email або пароль.', 'error')
            return render_template('login.html', next_url=target), 401

        session.clear()
        session['user_id'] = user['id']
        flash('Ви увійшли.', 'success')
        if target:
            return redirect(target)
        if user['role'] == 'admin':
            return redirect(url_for('admin.admin'))
        return redirect(url_for('auth.profile'))

    return render_template('login.html', next_url=target)


@auth_bp.route('/logout', methods=['POST'])
def logout():
    _validate_csrf()
    session.clear()
    flash('Ви вийшли з облікового запису.', 'success')
    return redirect(url_for('home'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
def profile():
    user = get_current_user()
    if user is None:
        return redirect(url_for('auth.login', next=request.full_path))
    if user['role'] == 'admin':
        return redirect(url_for('admin.admin'))

    if request.method == 'POST':
        _validate_csrf()
        name = request.form.get('name', '').strip()
        address = request.form.get('address', '').strip()
        if not name or len(name) > 100 or len(address) > 300:
            flash("Перевірте ім'я та адресу.", 'error')
            return redirect(url_for('auth.profile'))
        models.update_user_profile(user['id'], name, address)
        g.current_user = models.get_user_by_id(user['id'])
        flash('Профіль оновлено.', 'success')
        return redirect(url_for('auth.profile'))

    return render_template(
        'profile.html',
        user=user,
        orders=models.get_user_orders(user['id']),
    )


@auth_bp.route('/profile/orders/<int:order_id>')
def profile_order_details(order_id):
    user = get_current_user()
    if user is None:
        return redirect(url_for('auth.login', next=request.full_path))
    if user['role'] == 'admin':
        return redirect(url_for('admin.admin'))

    order, items = models.get_user_order_details(user['id'], order_id)
    if order is None:
        abort(404)

    return render_template(
        'profile_order_details.html',
        order=order,
        items=items,
    )
