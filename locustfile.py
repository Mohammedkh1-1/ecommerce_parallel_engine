from locust import HttpUser, between, task


class EcommerceUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def list_products(self):
        self.client.get('/api/catalog/products/')

    @task(1)
    def popular_products(self):
        self.client.get('/api/catalog/products/popular/')

    @task(1)
    def health(self):
        self.client.get('/')
