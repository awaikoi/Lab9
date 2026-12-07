import sqlite3

from flask import current_app, jsonify, render_template, request
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def error_response(message, status, details=None):
    body = {'error': {'code': status, 'message': message}}
    if details:
        body['error']['details'] = details
    return jsonify(body), status


def _is_api():
    return request.path.startswith('/api/')


def _http_error_title(status_code):
    return {
        400: 'Некоректний запит',
        403: 'Доступ обмежено',
        404: 'Сторінку не знайдено',
        405: 'Метод недоступний',
        413: 'Файл занадто великий',
        429: 'Забагато запитів',
    }.get(status_code, 'Сталася помилка')


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(e):
        return error_response(e.message, e.status, e.details)

    @app.errorhandler(HTTPException)  # 404, 405, 413 тощо
    def handle_http_error(e):
        if not _is_api():
            return render_template(
                'error.html',
                status_code=e.code,
                title=_http_error_title(e.code),
                message=e.description,
            ), e.code
        return error_response(e.description, e.code)

    @app.errorhandler(500)
    def handle_internal_server_error(e):
        if _is_api():
            return error_response('Внутрішня помилка сервера', 500)
        return render_template(
            'error.html',
            status_code=500,
            title='Щось пішло не так',
            message='На сервері сталася непередбачувана помилка. Спробуйте ще раз трохи пізніше.',
        ), 500

    @app.errorhandler(sqlite3.IntegrityError)  # страховка: дубль, FK
    def handle_integrity(e):
        if not _is_api():
            raise e
        return error_response("Конфлікт даних: дубль або запис пов'язаний з іншими", 409)

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        if not _is_api():
            raise e
        current_app.logger.exception(e)
        return error_response('Внутрішня помилка сервера', 500)
