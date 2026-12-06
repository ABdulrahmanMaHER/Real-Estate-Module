import json
import logging
from odoo.tests import HttpCase, tagged

_logger = logging.getLogger(__name__)


# The tags ensure this test only runs AFTER your module is fully installed
# and the Werkzeug HTTP routing map is completely built.
@tagged('post_install', '-at_install')
class TestPropertyAPI(HttpCase):

    @classmethod
    def setUpClass(cls):
        super(TestPropertyAPI, cls).setUpClass()

        # 1. Prepare the Database
        # This creates a dummy property in the test database so we have data to fetch
        cls.test_property = cls.env['property'].create({
            'name': 'API Test Villa',
            'expected_price': 5000000,
            'description': 'A beautiful test villa',
            'state': 'new'
        })

        # We will use Odoo's default admin user for the JWT login
        cls.db_name = cls.env.cr.dbname
        cls.login = 'admin'
        cls.password = 'admin'

    def test_01_api_security_rejection(self):
        """Test that the API blocks requests without a JWT"""
        _logger.info("Running Test 1: Testing Security Rejection...")

        # We attempt to fetch properties without an Authorization header
        response = self.url_open('/v1/properties')

        # We ASSERT (demand) that the server returns a 401 Unauthorized status
        self.assertEqual(response.status_code, 401, "SECURITY FAILED: The API allowed unauthorized access!")

    def test_02_api_jwt_login_and_fetch(self):
        """Test the full flow: Login -> Get Token -> Fetch Data"""
        _logger.info("Running Test 2: Testing Full JWT Flow...")

        # 1. Simulate the Mobile App sending the login POST request
        login_payload = json.dumps({
            'db': self.db_name,
            'login': self.login,
            'password': self.password
        })

        login_response = self.url_open(
            url='/v1/login',
            data=login_payload,
            headers={'Content-Type': 'application/json'}
        )

        # Demand a 200 OK status
        self.assertEqual(login_response.status_code, 200, "API Login Endpoint failed!")

        # Extract the JWT from the JSON response
        response_data = login_response.json()
        token = response_data.get('access_token')

        # Demand that the token actually exists
        self.assertTrue(token, "Login succeeded but failed to return a JWT!")

        # 2. Simulate the Mobile App fetching properties using the new token
        headers = {
            'Authorization': f'Bearer {token}',
            'Accept-Language': 'en'
        }

        prop_response = self.url_open('/v1/properties', headers=headers)

        self.assertEqual(prop_response.status_code, 200, "Failed to fetch properties with valid JWT!")

        # 3. Verify the actual data
        prop_data = prop_response.json()

        # Demand that the 'data' array has at least 1 property (the one we created in setUpClass)
        self.assertGreaterEqual(len(prop_data.get('data', [])), 1)

        # Demand that the data matches what we inserted
        first_property_name = prop_data['data'][0]['name']
        self.assertEqual(first_property_name, 'API Test Villa', "The API returned the wrong property data!")