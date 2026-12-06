from odoo import models
from odoo.http import request
from werkzeug.exceptions import Unauthorized

class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _auth_method_api_key(cls):
        # 1. THE CORS BYPASS: If the browser is just sending a Preflight check,
        # return a successful empty response immediately. Do not check for tokens!
        if request.httprequest.method == 'OPTIONS':
            return request.make_response()

        api_key = request.httprequest.headers.get('Authorization')
        if not api_key:
            raise Unauthorized("Missing Authorization header")

        uid = request.env['res.users.apikeys'].sudo()._check_credentials(scope='rpc', key=api_key)
        if not uid:
            raise Unauthorized("Invalid API key")

        request.update_env(user=uid)