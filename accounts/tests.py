from rest_framework.test import APITestCase


class AccountApiTests(APITestCase):
    def test_user_can_register_and_receive_tokens(self):
        response = self.client.post('/api/accounts/register/', {
            'username': 'joelle',
            'email': 'joelle@example.com',
            'password': 'StrongPass123!',
            'password_confirm': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn('tokens', response.data)
        self.assertIn('access', response.data['tokens'])
