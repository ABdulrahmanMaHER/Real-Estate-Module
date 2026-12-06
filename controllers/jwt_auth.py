import jwt
import datetime
import json
import os
from odoo import http ,tools
from odoo.http import request

def get_jwt_secret():
    secret = tools.config.get('jwt_secret_key')

    if not secret:
        secret = os.environ.get('JWT_SECRET_KEY')

    if not secret:
        raise ValueError("CRITICAL SECURITY ERROR: jwt_secret_key is missing from odoo.conf and Environment Variables.")

    return secret

class AuthAPI(http.Controller):

    @http.route('/v1/login', type='http', auth='public', methods=['POST'], csrf=False)
    def api_login(self, **kwargs):
        try:
            payload = json.loads(request.httprequest.data)
            db = payload.get('db')
            login = payload.get('login')
            password = payload.get('password')

            if not db or not login or not password:
                return request.make_response(
                    json.dumps({'error': 'Missing db, login, or password'}),
                    headers={'Content-Type': 'application/json'},
                    status=400
                )

            # 1. Ask Odoo core to verify the credentials
            uid = request.session.authenticate(db, login, password)

            if not uid:
                return request.make_response(
                    json.dumps({'error': 'Invalid credentials'}),
                    headers={'Content-Type': 'application/json'},
                    status=401
                )

            # 2. Define the token payload
            expiration = datetime.datetime.utcnow() + datetime.timedelta(hours=10)

            token_payload = {
                'uid': uid,
                'db': db,
                'exp': expiration
            }

            # 3. Cryptographically sign the token using your secret key
            SECRET_KEY = get_jwt_secret()
            token = jwt.encode(token_payload, SECRET_KEY, algorithm='HS256')

            # 4. Return the token to the frontend
            return request.make_response(
                json.dumps({
                    'message': 'Login successful',
                    'access_token': token,
                    'expires_in': 36000
                }),
                headers={'Content-Type': 'application/json'},
                status=200
            )

        except Exception as e:
            return request.make_response(
                json.dumps({'error': 'SERVER_ERROR', 'message': str(e)}),
                headers={'Content-Type': 'application/json'},
                status=500
            )