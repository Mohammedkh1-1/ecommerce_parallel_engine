from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class DashboardTests(TestCase):
    def test_system_health_endpoint(self):
        user = User.objects.create_user(username='adminish', password='StrongPass123!')
        client = APIClient()
        client.force_authenticate(user)
        response = client.get('/api/dashboard/system-health/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('database_health', response.data)
