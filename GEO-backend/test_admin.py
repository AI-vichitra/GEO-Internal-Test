"""Run with python -m unittest test_admin from GEO-backend. No database writes."""
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import app
from services import admin


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(admin, "demo", None))
        self.client = TestClient(app.app)
        self.addCleanup(self.client.close)
        self.account = dict(id=str(uuid4()), email="admin@example.test",
                            is_active=True, role="admin")
        self.headers = {"Authorization": "Bearer " + app.create_jwt_token(self.account["id"])}
        self.enterContext(patch.object(admin, "admin_enabled", True))
        self.db = self.enterContext(patch.object(admin, "users_db"))
        self.enterContext(patch.object(app, "get_user_by_id", return_value=self.account))

    def test_access(self):
        self.assertEqual(self.client.get("/api/admin/stats").status_code, 401)
        self.account["role"] = "user"
        for path in ("stats", "users"):
            self.assertEqual(self.client.get("/api/admin/" + path, headers=self.headers).status_code, 403)
        self.assertEqual(self.change(uuid4(), False).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers).status_code, 200)
        self.account["is_active"] = False
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers).status_code, 403)
        self.assertEqual(self.client.get("/api/users/me", headers=self.headers).json()["user"], None)

    def test_counts_and_filter(self):
        self.db.rpc.return_value.execute.return_value.data = {"total": 21, "paid": 3}
        self.assertEqual(self.client.get("/api/admin/stats", headers=self.headers).json()["free"], 18)
        query = self.db.table.return_value.select.return_value
        query.ilike.return_value = query.eq.return_value = query.order.return_value = query
        result = query.range.return_value.execute.return_value
        result.data, result.count = [], 0
        response = self.client.get("/api/admin/users?q=alice&active=false&page=2", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        query.ilike.assert_called_once_with("email", "%alice%")
        query.eq.assert_called_once_with("is_active", False)
        query.range.assert_called_once_with(20, 39)
        self.assertNotIn("password", self.db.table.return_value.select.call_args.args[0])

    def enable_demo(self):
        self.enterContext(patch.object(admin, "admin_enabled", False))
        self.enterContext(patch.object(admin, "demo", admin.DemoDirectory()))
        self.account.pop("role")
        self.account.pop("is_active")
        self.client = TestClient(app.app, base_url="http://localhost:8000",
                                 client=("127.0.0.1", 50000), headers=self.headers)
        self.addCleanup(self.client.close)

    def test_demo_access(self):
        self.enable_demo()
        self.assertEqual(self.client.get("/api/admin/users").status_code, 403)
        self.assertEqual(self.change(uuid4(), True).status_code, 403)
        self.account["email"] = "vipin@cogculture.agency"
        for headers in ({"origin": "https://external.example"}, {"host": "remote.example"},
                        {"x-forwarded-for": "192.0.2.1"}):
            self.assertEqual(self.client.get("/api/admin/stats", headers=headers).status_code, 403)
        remote = TestClient(app.app, base_url="http://localhost", client=("192.0.2.1", 3030))
        self.addCleanup(remote.close)
        self.assertEqual(remote.get("/api/admin/stats", headers=self.headers).status_code, 403)
        self.assertFalse(self.db.mock_calls)

    @patch.object(app, "get_subscription_status", return_value={"is_active": False})
    @patch.object(app, "verify_password", return_value=True)
    def test_demo_directory(self, *_):
        self.enable_demo()
        self.account["email"] = "vipin@cogculture.agency"
        with patch.object(app, "get_user_by_email", return_value={**self.account, "password_hash": "test"}):
            login = self.client.post("/api/auth/login", json={"email": self.account["email"], "password": "test"})
            self.assertEqual(login.json()["role"], "admin")
        self.assertEqual(self.client.get("/api/auth/me").json()["user"]["role"], "admin")
        counts = self.client.get("/api/admin/stats").json()
        self.assertTrue(counts["test_mode"])
        self.assertEqual(counts["total"], 32)
        self.assertEqual(len(self.client.get("/api/admin/users?page=2").json()["users"]), 12)
        url = "/api/admin/users?q=member01&active=true"
        key = self.client.get(url).json()["users"][0]["id"]
        self.assertEqual(self.change(key, False).status_code, 200)
        self.assertEqual(self.client.get(url).json()["total"], 0)
        self.assertEqual(self.client.get("/api/admin/stats").json()["active"], counts["active"] - 1)
        self.assertEqual(self.change(key, True).status_code, 200)
        self.assertEqual(self.change(uuid4(), False).status_code, 409)
        self.assertFalse(self.db.mock_calls)

    def change(self, target, enabled):
        return self.client.patch(f"/api/admin/users/{target}/status",
                                 headers=self.headers, json={"is_active": enabled})

    def test_status(self):
        self.assertEqual(self.change(self.account["id"], False).status_code, 403)
        self.assertEqual(self.change(uuid4(), "false").status_code, 422)
        self.db.rpc.assert_not_called()
        target = uuid4()
        self.db.rpc.return_value.execute.return_value.data = True
        for enabled in (False, True):
            self.assertEqual(self.change(target, enabled).status_code, 200)
            self.db.rpc.assert_called_with("admin_set_status", {
                "actor": self.account["id"], "target": str(target), "enabled": enabled})
        self.db.rpc.return_value.execute.return_value.data = False
        self.assertEqual(self.change(target, False).status_code, 409)

    @patch.dict("os.environ", GOOGLE_CLIENT_ID="test")
    @patch.object(app, "verify_password", return_value=True)
    @patch.object(app.id_token, "verify_oauth2_token", return_value={"email": "admin@example.test", "sub": "1"})
    def test_disabled_login(self, *_):
        query = self.db.table.return_value.update.return_value
        query.eq.return_value = query
        query.execute.return_value.data = []
        with patch.object(app, "get_user_by_email", return_value={**self.account, "password_hash": "test"}):
            for route, body in [("login", {"email": self.account["email"], "password": "test"}),
                                ("google", {"token": "test"})]:
                response = self.client.post("/api/auth/" + route, json=body)
                self.assertEqual(response.status_code, 403)
                self.assertNotIn("token", response.json())
        query.eq.assert_any_call("is_active", True)
