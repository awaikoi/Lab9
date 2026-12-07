import os
import secrets
from datetime import datetime

import sqlite3

from flask import Flask, redirect, render_template, send_from_directory, url_for

import models

from routes import admin_bp, auth_bp, feedback_bp, shop_bp, api_v1, api_v2
from routes.api.errors import register_error_handlers
from routes.auth import csrf_token, get_current_user

from flasgger import Swagger

app = Flask(__name__)
app.config['DATABASE'] = os.environ.get('DATABASE', os.path.join(app.root_path, 'db.sqlite'))
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['ADMIN_EMAIL'] = os.environ.get('ADMIN_EMAIL')
app.config['ADMIN_PASSWORD'] = os.environ.get('ADMIN_PASSWORD')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE') == '1'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024 + 256 * 1024
app.register_blueprint(api_v1)
app.register_blueprint(api_v2)
register_error_handlers(app)

swagger = Swagger(app, template={
    'info': {'title': 'Shop API', 'description': 'REST API інтернет-магазину', 'version': '2.0'},
    'definitions': {
        'Error': {
            'type': 'object',
            'properties': {'error': {'type': 'object', 'properties': {
                'code': {'type': 'integer', 'example': 404},
                'message': {'type': 'string', 'example': 'Товар не знайдено'},
                'details': {'type': 'object'},
            }}},
        },
    },
})

app.teardown_appcontext(models.close_db)

with app.app_context():
    models.init_db()

app.register_blueprint(feedback_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(shop_bp)


@app.context_processor
def inject_globals():
    return {
        'current_year': datetime.now().year,
        'current_user': get_current_user(),
        'csrf_token': csrf_token,
    }


@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/api-demo')
def api_demo():
    return redirect(url_for('admin.api_demo'))

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(app.static_folder, 'favicon.svg', mimetype='image/svg+xml')

@app.route('/health')
def health():
    try:
        models.get_db().execute('SELECT 1')
        return {'status': 'healthy', 'database': 'connected'}, 200
    except sqlite3.Error as e:
        return {'status': 'unhealthy', 'error': str(e)}, 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000,
            debug=os.environ.get('FLASK_DEBUG') == '1')
