import hashlib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from oneroot_erp.app import create_app
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, TenantPortalAccount, User
from oneroot_erp.security import LoginThrottle, hash_password, is_cross_site_request, verify_password


def old_hash(password):
    return "sha256:" + hashlib.sha256(password.encode()).hexdigest()


class PasswordAndThrottleTests(unittest.TestCase):
    def test_hashes_are_salted_and_verify(self):
        first, second = hash_password("market day"), hash_password("market day")
        self.assertNotEqual(first, second)
        self.assertLess(len(first), 255)
        self.assertTrue(verify_password(" market  day ", first))
        self.assertFalse(verify_password("wrong", first))
        self.assertFalse(verify_password(first, first))
        self.assertFalse(verify_password("anything", ""))

    def test_limit_expires_and_success_resets_it(self):
        now = [0.0]
        throttle = LoginThrottle(per_person=2, per_total=4, window_seconds=60, clock=lambda: now[0])
        self.assertTrue(throttle.attempt("staff", "ama", "1.1.1.1"))
        throttle.succeeded("staff", "ama", "1.1.1.1")
        self.assertEqual([throttle.attempt("staff", "ama", "1.1.1.1") for _ in range(3)], [True, True, False])
        self.assertTrue(throttle.attempt("staff", "kofi", "1.1.1.1"))
        now[0] = 61
        self.assertTrue(throttle.attempt("staff", "ama", "1.1.1.1"))

    def test_account_total_limits_guessing_from_many_addresses(self):
        throttle = LoginThrottle(per_person=2, per_total=4)
        results = [throttle.attempt("staff", "ama", f"1.1.1.{number}") for number in range(5)]
        self.assertEqual(results, [True] * 4 + [False])

    def test_cross_site_detection(self):
        host = "oneroot.shop"
        self.assertTrue(is_cross_site_request("POST", {"Sec-Fetch-Site": "cross-site"}, host))
        self.assertTrue(is_cross_site_request("POST", {"Origin": "https://evil.example"}, host))
        self.assertTrue(is_cross_site_request("POST", {"Origin": "null"}, host))
        self.assertFalse(is_cross_site_request("POST", {"Origin": "https://OneRoot.shop"}, host))
        self.assertFalse(is_cross_site_request("POST", {"Sec-Fetch-Site": "same-origin"}, host))
        self.assertFalse(is_cross_site_request("GET", {"Sec-Fetch-Site": "cross-site"}, host))


class SignInRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        config = replace(
            load_config(),
            database_url=f"sqlite:///{Path(self.temp.name) / 'test.db'}",
            admin_username="owner",
            admin_password="configured-password",
        )
        self.app = create_app(config)
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config["SESSION_LOCAL"]
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id="owner", username="owner", role="owner", password_hash=old_hash("old password")))
        db.add(TenantPortalAccount(id="tenant", suite="Suite 1", tenant_name="Test Tenant",
                                   username="tenant", password_hash=old_hash("tenant password")))
        db.commit()
        self.sessions.remove()
        self.client = self.app.test_client()

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def stored_hash(self, model, key):
        value = self.sessions().get(model, key).password_hash
        self.sessions.remove()
        return value

    def sign_in(self, path="/app/login", username="owner", password="old password", **kwargs):
        return self.client.post(path, data={"username": username, "password": password}, **kwargs)

    def test_existing_staff_and_tenant_passwords_work_and_are_upgraded(self):
        for path, username, password, model in (
            ("/app/login", "owner", "old password", User),
            ("/tenant/login", "tenant", "tenant password", TenantPortalAccount),
        ):
            with self.subTest(path=path):
                for _ in range(2):
                    self.assertEqual(self.sign_in(path, username, password).status_code, 302)
                    self.assertTrue(self.stored_hash(model, username).startswith("scrypt:"))
                    self.client = self.app.test_client()

    def test_failed_sign_in_does_not_change_the_stored_password(self):
        self.assertEqual(self.sign_in(password="wrong").status_code, 200)
        self.assertEqual(self.stored_hash(User, "owner"), old_hash("old password"))

    def test_repeated_failures_are_blocked_per_connection(self):
        for path, username, password in (("/app/login", "owner", "old password"),
                                         ("/tenant/login", "tenant", "tenant password")):
            with self.subTest(path=path):
                headers = {"DO-Connecting-IP": "10.0.0.1"}
                for _ in range(5):
                    self.assertEqual(self.sign_in(path, username, "wrong", headers=headers).status_code, 200)
                blocked = self.sign_in(path, username, password, headers=headers)
                self.assertEqual(blocked.status_code, 429)
                self.assertIn(b"Too many sign-in attempts", blocked.data)
                elsewhere = self.sign_in(path, username, password, headers={"DO-Connecting-IP": "10.0.0.2"})
                self.assertEqual(elsewhere.status_code, 302)

    def test_other_websites_cannot_submit_workspace_forms(self):
        self.sign_in()
        cross_site = {"Sec-Fetch-Site": "cross-site"}
        self.assertEqual(self.client.post("/app/logout", headers=cross_site).status_code, 403)
        self.assertEqual(self.client.post("/tenant/requests", headers=cross_site).status_code, 403)
        api = self.client.post("/app/api/pos/orders", json={}, headers=cross_site)
        self.assertEqual((api.status_code, api.json["ok"]), (403, False))
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], "owner")
        self.assertEqual(self.client.post("/app/logout", headers={"Sec-Fetch-Site": "same-origin"}).status_code, 302)

    def test_session_cookie_is_same_site(self):
        self.assertIn("SameSite=Lax", self.sign_in().headers["Set-Cookie"])

    def test_configured_password_cannot_sign_in_during_a_database_outage(self):
        self.app.config.update(DATABASE_READY=False, DATABASE_NEXT_RETRY_AT=float("inf"))
        self.sign_in(password="configured-password")
        self.app.config["DATABASE_READY"] = True
        self.client.get("/app/reconnecting")
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)


if __name__ == "__main__":
    unittest.main()
