from datetime import datetime
from odoo import http, tools
from odoo.http import request
from odoo.exceptions import ValidationError, MissingError, AccessError
from functools import wraps
import jwt
import os
import json
import logging

_logger = logging.getLogger(__name__)


def get_jwt_secret():
    secret = tools.config.get('jwt_secret_key')

    if not secret:
        secret = os.environ.get('JWT_SECRET_KEY')

    if not secret:
        raise ValueError("CRITICAL SECURITY ERROR: jwt_secret_key is missing from odoo.conf and Environment Variables.")

    return secret


def jwt_auth(func):
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        # 1. THE CORS BYPASS: If the browser is just sending a Preflight check,
        # return a successful empty response immediately. Do not check for tokens!
        if request.httprequest.method == 'OPTIONS':
            return request.make_response()

        # 1. Look for the Authorization header
        auth_header = request.httprequest.headers.get('Authorization')

        if not auth_header or not auth_header.startswith('Bearer '):
            return request.make_response(
                json.dumps(
                    {'error': 'UNAUTHORIZED', 'message': 'Missing or formatted incorrectly. Expected: Bearer <token>'}),
                headers={'Content-Type': 'application/json'},
                status=401
            )

        # 2. Extract the actual token string
        token = auth_header.split(' ')[1]

        try:
            # 3. Decode and verify the signature using your secret key
            SECRET_KEY = get_jwt_secret()
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])

            # 4. Extract the User ID from the valid token
            uid = payload.get('uid')

            request.update_env(user=uid)

        except jwt.ExpiredSignatureError:
            return request.make_response(
                json.dumps({'error': 'UNAUTHORIZED', 'message': 'Token expired. Please login again.'}),
                headers={'Content-Type': 'application/json'},
                status=401
            )
        except jwt.InvalidTokenError:
            return request.make_response(
                json.dumps({'error': 'UNAUTHORIZED', 'message': 'Invalid token signature.'}),
                headers={'Content-Type': 'application/json'},
                status=401
            )

        return func(self, *args, **kwargs)

    return wrapper


def api_error_handler(func):
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except ValidationError as e:
            request.env.cr.rollback()
            return request.make_json_response({'error': 'VALIDATION_FAILED', 'message': str(e)}, status=400)
        except MissingError as e:
            request.env.cr.rollback()
            return request.make_json_response({'error': 'NOT_FOUND', 'message': str(e)}, status=404)
        except AccessError as e:
            request.env.cr.rollback()
            return request.make_json_response({'error': 'FORBIDDEN', 'message': str(e)}, status=403)
        except Exception as e:
            request.env.cr.rollback()
            _logger.error(str(e))
            return request.make_json_response(
                {'error': 'SERVER_ERROR', 'message': 'An unexpected error occurred. Please try again later.'},
                status=500
            )
    return wrapper


class PropertyAPIController(http.Controller):

    @http.route('/v1/test', type='http', auth='api_key', methods=['GET'])
    @api_error_handler
    def test(self, **kwargs):
        return request.make_json_response(
            {"message": f"inside test {datetime.now()}"}
        )

    @http.route('/v1/create_property', type='http', auth='api_key', methods=['POST'], csrf=False)
    @api_error_handler
    def create_properties(self, **kwargs):
        payload = json.loads(request.httprequest.data)
        properties_list = payload.get("properties", [])

        if not properties_list:
            raise ValidationError('No properties found in payload. Ensure the key is "properties".')

        properties_vals_list = []

        for index, prop in enumerate(properties_list):

            required_keys = [
                'property_name', 'property_desc', 'post_code',
                'property_date_availability', 'property_expected_selling_date',
                'property_expected_price', 'property_selling_price',
                'property_state', 'property_owner', 'property_has_garage',
                'property_has_facade', 'property_has_garden'
            ]

            missing_keys = [key for key in required_keys if prop.get(key) is None or prop.get(key) == ""]
            if missing_keys:
                raise ValidationError(
                    f'Property at index {index} is missing required fields: {", ".join(missing_keys)}')

            if len(str(prop.get("post_code"))) != 5 or not str(prop.get("post_code")).isdigit():
                raise ValidationError(f'Invalid post code format for property at index {index}')

            try:
                date_avail = datetime.strptime(prop.get('property_date_availability'), '%d/%m/%Y').date()
                date_sell = datetime.strptime(prop.get('property_expected_selling_date'), '%d/%m/%Y').date()
            except ValueError:
                raise ValidationError(f'Invalid date format at index {index}. Expected DD/MM/YYYY.')

            if prop.get('property_image'):
                image_data = prop.get('property_image').split(',')[1] if ',' in prop.get(
                    'property_image') else prop.get('property_image')
            else:
                image_data = False

            if prop.get('property_has_garage') in [1, 'true', True]:
                has_garage = True
            elif prop.get('property_has_garage') in [0, 'false', False]:
                has_garage = False
            else:
                raise ValidationError(f'Invalid value for property_has_garage at index {index}')

            if prop.get('property_has_facade') in [1, 'true', True]:
                has_facade = True
            elif prop.get('property_has_facade') in [0, 'false', False]:
                has_facade = False
            else:
                raise ValidationError(f'Invalid value for property_has_facade at index {index}')

            if prop.get('property_has_garden') in [1, 'true', True]:
                has_garden = True
            elif prop.get('property_has_garden') in [0, 'false', False]:
                has_garden = False
            else:
                raise ValidationError(f'Invalid value for property_has_garden at index {index}')

            garage_orientation = prop.get('garage_orientation')
            if garage_orientation and has_garage:
                garage_orientation = garage_orientation.lower().strip()
                if garage_orientation not in ['north', 'south', 'east', 'west']:
                    raise ValidationError(f'Invalid value for garage_orientation at index {index}')

            property_owner = prop.get('property_owner')
            owner = request.env['res.partner'].search([('name', '=', property_owner)], limit=1)

            if owner:
                owner_id = owner.id
            else:
                new_owner = request.env['res.partner'].create({
                    'name': property_owner,
                    'phone': prop.get('property_owner_phone') or '01064068910',
                    'email': prop.get('property_owner_email') or 'maherabdo261@gmail.com'
                })
                owner_id = new_owner.id

            line_ids = []
            if 'bedrooms_details' in prop:
                line_ids = [(0, 0, {
                    'area': room.get('area'),
                    'description': room.get('description'),
                    'type': room.get('room_type')
                }) for room in prop.get('bedrooms_details')]

            properties_vals_list.append({
                'name': prop.get('property_name'),
                'image': image_data,
                'description': prop.get('property_desc'),
                'post_code': prop.get('post_code'),
                'date_availability': date_avail,
                'expected_selling_date': date_sell,
                'expected_price': prop.get('property_expected_price'),
                'selling_price': prop.get('property_selling_price'),
                'has_garage': has_garage,
                'garage_orientation': garage_orientation if has_garage else "north",
                'garage_area': prop.get('garage_area') if has_garage else 0.0,
                'has_facade': has_facade,
                'facades': prop.get('property_facades') if has_facade else 0,
                'has_garden': has_garden,
                'garden_area': prop.get('property_garden_area') if has_garden else 0.0,
                'state': prop.get('property_state'),
                'partner_id': owner_id,
                'line_ids': line_ids
            })

        new_properties = request.env['property'].create(properties_vals_list)

        return request.make_json_response({
            'message': f'{len(new_properties)} Properties created successfully',
            'property_ids': new_properties.ids
        }, status=201)

    @http.route('/v1/update_property', type='http', auth='api_key', methods=['PUT'], csrf=False)
    @api_error_handler
    def update_property(self, **kwargs):
        try:
            payload = json.loads(request.httprequest.data)
        except json.JSONDecodeError:
            raise ValidationError('Invalid JSON format in request body.')

        data = payload.get("data", {})
        filters = payload.get("filters", [])

        if not isinstance(data, dict):
            raise ValidationError('"data" must be a dictionary, not a list.')

        ALLOWED_UPDATE_FIELDS = {
            'name', 'description', 'expected_price', 'selling_price', 'state',
            'has_garage', 'garage_orientation', 'garage_area',
            'has_facade', 'facades', 'has_garden', 'garden_area', 'owner'
        }
        unknown = set(data.keys()) - ALLOWED_UPDATE_FIELDS
        if unknown:
            raise ValidationError(f'Cannot update: {", ".join(unknown)}')

        if not filters:
            raise ValidationError('No filters provided. At least one filter is required to update properties.')

        domain = []
        for i in range(len(filters) - 1):
            domain.append('&')
        domain.extend(filters)

        properties = request.env['property'].search(domain)

        if not properties:
            raise MissingError('No properties found matching the filter criteria')

        if data and 'owner' in data:
            owner_name = data.pop('owner')
            owner = request.env['res.partner'].search([('name', '=', owner_name)], limit=1)
            if owner:
                data['partner_id'] = owner.id
            else:
                new_owner = request.env['res.partner'].create({
                    'name': owner_name,
                    'phone': data.get('owner_phone', '01064068910'),
                    'email': data.get('owner_email', 'maherabdo261@gmail.com')
                })
                data['partner_id'] = new_owner.id

            data.pop('owner_phone', None)
            data.pop('owner_email', None)

        properties.write(data)

        return request.make_json_response({'message': f'{len(properties)} Properties updated successfully'}, status=200)

    @http.route('/v1/delete_property', type='http', auth='api_key', methods=['DELETE'], csrf=False)
    @api_error_handler
    def delete_property(self, **kwargs):
        income_param = kwargs.get('income')
        if not income_param:
            raise ValidationError('Missing required parameter: income')

        allowed_operators = ['<=', '>=', '!=', '=', '<', '>']
        operator = '='
        value_str = str(income_param).strip()

        if value_str[:2] in allowed_operators:
            operator = value_str[:2]
            value_str = value_str[2:].strip()
        elif value_str[:1] in allowed_operators:
            operator = value_str[:1]
            value_str = value_str[1:].strip()

        try:
            target_income = int(value_str)
        except ValueError:
            raise ValidationError('Invalid parameter: income value must be an integer')

        domain = [('income', operator, target_income)]
        properties = request.env['property'].search(domain)

        if not properties:
            raise MissingError(f'No properties found where income {operator} {target_income}')

        deleted_count = len(properties)
        properties.unlink()

        return request.make_json_response({'message': f'Successfully deleted {deleted_count} properties.'}, status=200)

    @http.route('/v1/get_list_of_properties', type='http', auth='public', methods=['GET', 'OPTIONS'], csrf=False,cors='*')
    @jwt_auth
    @api_error_handler
    def get_list_of_properties(self, **kwargs):
        client_lang = request.httprequest.headers.get('Accept-Language', 'en').lower()

        odoo_lang_code = 'en_US'
        if 'ar' in client_lang:
            odoo_lang_code = 'ar_001'

        limit = int(kwargs.get('limit', 10))
        page = int(kwargs.get('page', 1))

        if page < 1:
            page = 1

        offset = (page - 1) * limit

        domain = []

        if 'status' in kwargs:
            status_list = [st.strip() for st in kwargs.get('status').split(',')]
            domain.append(('state', 'in', status_list))

        if 'date_availability' in kwargs:
            domain.append(('date_availability', '=', kwargs.get('date_availability')))

        properties = request.env['property'].with_context(lang=odoo_lang_code).search(domain, offset=offset,
                                                                                      limit=limit)
        if not properties:
            raise MissingError('No properties found for the given criteria')

        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')

        result_list = []
        for prop in properties:
            if prop.image:
                image_url = f"{base_url}/web/image/property/{prop.id}/image"
            else:
                image_url = False

            result_list.append({
                'id': prop.id,
                'property_name': prop.name,
                'property_desc': prop.description,
                'post_code': prop.post_code,
                'property_date_availability': prop.date_availability.strftime(
                    '%d/%m/%Y') if prop.date_availability else None,
                'property_expected_selling_date': prop.expected_selling_date.strftime(
                    '%d/%m/%Y') if prop.expected_selling_date else None,
                'property_expected_price': prop.expected_price,
                'property_selling_price': prop.selling_price,
                'property_state': prop.state,
                'property_owner': prop.partner_id.name if prop.partner_id else None,
                'image_url': image_url
            })

        if result_list:
            return request.make_response(
                json.dumps({
                    'message': 'Properties retrieved successfully',
                    'page': page,
                    'limit': limit,
                    'count': len(result_list),
                    'data': result_list
                }),
                headers={'Content-Type': 'application/json'},
                status=200
            )
        else:
            return request.make_response(
                json.dumps({'message': 'No properties found for the given criteria'}),
                headers={'Content-Type': 'application/json'},
                status=404
            )

    @http.route('/v1/property/<int:prop_id>/upload_contract', type='http', auth='public', methods=['POST'], csrf=False)
    @jwt_auth
    @api_error_handler
    def upload_property_contract(self, prop_id, **kwargs):
        payload = json.loads(request.httprequest.data)
        filename = payload.get('filename')
        file_base64 = payload.get('file_data')

        if not filename or not file_base64:
            raise ValidationError('Both "filename" and "file_data" are required in the payload.')

        property_record = request.env['property'].search([('id', '=', prop_id)])

        if not property_record:
            raise MissingError('Property not found for the given ID')

        # Odoo's Binary field natively expects a Base64 string, so we can pass it directly!
        property_record.write({
            'contract_filename': filename,
            'contract_file': file_base64
        })

        return request.make_response(
            json.dumps({
                'message': 'Contract uploaded successfully',
                'property_id': property_record.id
            }),
            headers={'Content-Type': 'application/json'},
            status=200
        )

    @http.route('/v1/property/<int:prop_id>/download_contract', type='http', auth='public', methods=['GET'], csrf=False)
    @jwt_auth
    @api_error_handler
    def download_property_contract(self, prop_id, **kwargs):
        property_record = request.env['property'].search([('id', '=', prop_id)])

        if not property_record or not property_record.contract_file:
            raise MissingError('Contract not found for this property')

        # We must decode it to a standard utf-8 string so JSON can serialize it
        file_base64_string = property_record.contract_file.decode('utf-8')

        return request.make_response(
            json.dumps({
                'filename': property_record.contract_filename if property_record.contract_filename else 'contract.pdf',
                'file_data': file_base64_string
            }),
            headers={'Content-Type': 'application/json'},
            status=200
        )
