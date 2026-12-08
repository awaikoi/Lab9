from flask import jsonify

import models
from . import api_v1
from ..auth import admin_required


@api_v1.route('/admin/analytics', methods=['GET'])
@admin_required
def admin_analytics():
    return jsonify(models.get_admin_analytics()), 200
