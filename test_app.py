import unittest
from app import app, init_db

class BrightKitTests(unittest.TestCase):
    def setUp(self):
        init_db(); app.config['TESTING']=True; self.client=app.test_client(); self.client.post('/api/logout')
    def test_public_page(self):
        response=self.client.get('/'); self.assertEqual(response.status_code,200)
    def test_login_required(self):
        response=self.client.get('/api/me'); self.assertEqual(response.status_code,401)
    def test_signup_validation(self):
        response=self.client.post('/api/signup',json={'name':'A','email':'bad','password':'123'}); self.assertEqual(response.status_code,400)
    def test_admin_required(self):
        response=self.client.get('/api/admin/users'); self.assertEqual(response.status_code,401)
    def test_reset_request_is_non_disclosing(self):
        response=self.client.post('/api/password/reset/request',json={'email':'nobody@example.com'}); self.assertEqual(response.status_code,200)

if __name__=='__main__': unittest.main()
