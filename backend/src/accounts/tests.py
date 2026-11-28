from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from axes.models import AccessAttempt
from config.security import TrustedProxyMiddleware
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import close_old_connections, transaction
from django.test import Client, RequestFactory, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .cleanup import BATCH_SIZE, cleanup_expired
from .models import AdmissionPool, ThrottleCache, User

PASSWORD = "Fictional moss river candle 729!"
NEXT_PASSWORD = "Another fictional ocean lantern 942!"
AUTH = "/api/auth/"


def post(client, action, data=None, **extra):
    return client.post(
        AUTH + action + "/", data=data or {}, content_type="application/json", **extra
    )


def make_user(name="alice", **extra):
    return User.objects.create_user(
        username=name, password=PASSWORD, expires_at=timezone.now() + timedelta(days=30), **extra
    )


class AccountTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()

    def signup(self, client=None, name="Alice", password=PASSWORD):
        return post(client or self.client, "signup", {"username": name, "password": password})

    def signin(self, client=None, name="alice", password=PASSWORD):
        return post(client or self.client, "login", {"username": name, "password": password})

    def test_signup_signout_signin_normalisation_and_server_owned_fields(self):
        response = self.signup()
        self.assertEqual(response.status_code, 201)
        user = User.objects.get()
        self.assertEqual(user.username, "alice")
        self.assertTrue(user.password.startswith("argon2$argon2id$"))
        self.assertFalse(user.is_guest or user.is_staff or user.is_superuser)
        self.assertTrue(response.json()["authenticated"])
        self.assertEqual(post(self.client, "logout").status_code, 200)
        self.assertFalse(self.client.get(AUTH + "session/").json()["authenticated"])
        self.assertEqual(self.signin(name="ALICE").status_code, 200)
        self.assertEqual(post(self.client, "logout").status_code, 200)
        self.assertEqual(
            post(
                self.client, "signup", {"username": "bob", "password": PASSWORD, "is_staff": True}
            ).status_code,
            400,
        )

    def test_validation_password_policy_and_duplicate_username(self):
        bad_names = ["ab", "a" * 31, "café", "demo_abc", "DeMo_abc", " has_space", "a-b"]
        for name in bad_names:
            cache.clear()
            with self.subTest(name=name):
                self.assertEqual(self.signup(name=name).status_code, 400)
        for secret in ["short", "x" * 129, "12345678901234567890", None]:
            cache.clear()
            with self.subTest(password=secret):
                self.assertEqual(self.signup(password=secret).status_code, 400)
        cache.clear()
        self.assertEqual(
            self.signup(name="northwind_harbor", password="northwind_harbor").status_code, 400
        )
        cache.clear()
        self.assertEqual(
            self.signup(password="  Unicode moss 🌿 river lantern 938!  ").status_code, 201
        )
        post(self.client, "logout")
        self.assertEqual(self.signup(name="ALICE").status_code, 409)
        self.assertEqual(User.objects.count(), 1)

    def test_explicit_csrf_for_anonymous_and_authenticated_mutations(self):
        client = Client(enforce_csrf_checks=True)
        data = {"username": "alice", "password": PASSWORD}
        for action in ["signup", "login", "logout"]:
            denied = post(client, action, data if action != "logout" else {})
            self.assertEqual(denied.status_code, 403)
            self.assertEqual(denied.json()["code"], "csrf_failed")
        token = client.get(AUTH + "csrf/").json()["csrf_token"]
        self.assertEqual(post(client, "signup", data, HTTP_X_CSRFTOKEN=token).status_code, 201)
        self.assertEqual(post(client, "logout", {}, HTTP_X_CSRFTOKEN=token).status_code, 403)
        token = client.get(AUTH + "csrf/").json()["csrf_token"]
        self.assertEqual(
            post(
                client, "change-password", {"current_password": PASSWORD, "password": NEXT_PASSWORD}
            ).status_code,
            403,
        )
        self.assertEqual(
            client.delete(AUTH + "account/", data={}, content_type="application/json").status_code,
            403,
        )
        self.assertEqual(post(client, "logout", {}, HTTP_X_CSRFTOKEN="x" * 64).status_code, 403)
        self.assertEqual(
            post(
                client, "logout", {}, HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://evil.test"
            ).status_code,
            403,
        )
        self.assertEqual(post(client, "logout", {}, HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_login_rotates_session_and_renews_account_but_not_on_reads(self):
        user = make_user()
        old = timezone.now() + timedelta(days=1)
        User.objects.filter(pk=user.pk).update(expires_at=old)
        session = self.client.session
        session["anonymous"] = True
        session.save()
        before = session.session_key
        now = timezone.now()
        with patch("django.utils.timezone.now", return_value=now):
            self.assertEqual(self.signin().status_code, 200)
        self.assertNotEqual(before, self.client.session.session_key)
        user.refresh_from_db()
        self.assertEqual(user.expires_at, now + timedelta(days=30))
        deadline = self.client.session["absolute_expiry"]
        with patch("django.utils.timezone.now", return_value=now + timedelta(hours=1)):
            self.assertTrue(self.client.get(AUTH + "session/").json()["authenticated"])
            self.assertEqual(self.client.session["absolute_expiry"], deadline)
        with patch("django.utils.timezone.now", return_value=now + timedelta(hours=12)):
            self.assertFalse(self.client.get(AUTH + "session/").json()["authenticated"])

    def test_expired_account_denied_before_cleanup_and_cannot_renew(self):
        user = make_user()
        self.signin()
        expired = timezone.now() - timedelta(seconds=1)
        User.objects.filter(pk=user.pk).update(expires_at=expired)
        self.assertFalse(self.client.get(AUTH + "session/").json()["authenticated"])
        self.assertEqual(self.signin().status_code, 401)
        self.assertTrue(User.objects.filter(pk=user.pk, expires_at=expired).exists())
        cleanup_expired()
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertEqual(cleanup_expired(), 0)

    def test_password_change_invalidates_two_sessions_and_requires_current_password(self):
        make_user()
        other = Client()
        self.signin()
        self.signin(other)
        self.assertEqual(
            post(
                self.client,
                "change-password",
                {"current_password": "wrong", "password": NEXT_PASSWORD},
            ).status_code,
            400,
        )
        self.assertEqual(
            post(
                self.client, "change-password", {"current_password": PASSWORD, "password": "weak"}
            ).status_code,
            400,
        )
        response = post(
            self.client,
            "change-password",
            {"username": "alice", "current_password": PASSWORD, "password": NEXT_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        for client in [self.client, other]:
            self.assertFalse(client.get(AUTH + "session/").json()["authenticated"])
        self.assertEqual(self.signin(password=PASSWORD).status_code, 401)
        self.assertEqual(self.signin(password=NEXT_PASSWORD).status_code, 200)

    def test_confirmed_deletion_only_removes_current_account(self):
        user = make_user()
        other = make_user("bob")
        self.signin()
        for data, status in [
            ({"current_password": PASSWORD}, 400),
            ({"current_password": "wrong", "confirm": True}, 400),
            ({"username": "alice", "current_password": PASSWORD, "confirm": True}, 200),
        ]:
            response = self.client.delete(
                AUTH + "account/", data=data, content_type="application/json"
            )
            self.assertEqual(response.status_code, status)
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertTrue(User.objects.filter(pk=other.pk).exists())
        self.assertFalse(self.client.get(AUTH + "session/").json()["authenticated"])

    def test_stale_settings_forms_leave_both_accounts_intact_with_the_same_password(self):
        original = make_user("alice")
        current = make_user("bob")
        self.assertEqual(self.signin(name="bob").status_code, 200)
        stale = {"username": "alice", "current_password": PASSWORD}
        with patch("accounts.views.current_password") as password_check:
            changed = post(self.client, "change-password", {**stale, "password": NEXT_PASSWORD})
            deleted = self.client.delete(
                AUTH + "account/", {**stale, "confirm": True}, content_type="application/json"
            )
            password_check.assert_not_called()
        for response in (changed, deleted):
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["code"], "account_changed")
        for user in (original, current):
            user.refresh_from_db()
            self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(self.client.get(AUTH + "session/").json()["user"]["username"], "bob")

    def test_axes_pair_lockout_cooldown_and_generic_errors(self):
        make_user()
        unknown = self.signin(name="unknown", password=NEXT_PASSWORD)
        wrong = self.signin(password=NEXT_PASSWORD)
        self.assertEqual(unknown.json(), wrong.json())
        for _ in range(3):
            self.assertEqual(self.signin(password=NEXT_PASSWORD).status_code, 401)
        locked = self.signin(password=NEXT_PASSWORD)
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked["Retry-After"], "900")
        self.assertEqual(self.signin().status_code, 429)
        other_ip = Client(REMOTE_ADDR="192.0.2.77")
        self.assertEqual(self.signin(other_ip).status_code, 200)
        AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.signin().status_code, 200)

    def test_axes_does_not_persist_request_queries_or_arbitrary_headers(self):
        response = self.client.post(
            AUTH + "login/?private=sentinel-do-not-store",
            {"username": "unknown", "password": PASSWORD},
            content_type="application/json",
            HTTP_USER_AGENT="sentinel-do-not-store",
            HTTP_ACCEPT="sentinel-do-not-store",
        )
        self.assertEqual(response.status_code, 401)
        attempt = AccessAttempt.objects.get()
        for value in [attempt.get_data, attempt.post_data, attempt.user_agent, attempt.http_accept]:
            self.assertNotIn("sentinel", value)
            self.assertNotIn(PASSWORD, value)

    def test_signup_and_current_password_throttles(self):
        for _ in range(3):
            self.assertEqual(self.signup(name="bad-").status_code, 400)
        self.assertEqual(self.signup().status_code, 429)
        cache.clear()
        make_user()
        self.signin()
        for _ in range(5):
            self.assertEqual(
                post(
                    self.client,
                    "change-password",
                    {"current_password": "wrong", "password": NEXT_PASSWORD},
                ).status_code,
                400,
            )
        limited = post(
            self.client,
            "change-password",
            {"current_password": PASSWORD, "password": NEXT_PASSWORD},
        )
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited)

    @override_settings(REGISTERED_ACCOUNT_LIMIT=1)
    def test_capacity_excludes_guests_inactive_and_expired_users(self):
        User.objects.create(username="old", expires_at=timezone.now() - timedelta(days=1))
        make_user("guest", is_guest=True)
        make_user("inactive", is_active=False)
        self.assertEqual(self.signup().status_code, 201)
        post(self.client, "logout")
        self.assertEqual(self.signup(name="bob").json()["code"], "registered_capacity")

    def test_cleanup_is_bounded_and_prunes_sessions_and_throttles(self):
        User.objects.bulk_create(
            [
                User(username=f"expired_{i}", expires_at=timezone.now())
                for i in range(BATCH_SIZE + 1)
            ]
        )
        make_user("retained")
        Session.objects.create(session_key="expired", session_data="", expire_date=timezone.now())
        ThrottleCache.objects.create(cache_key="old", value="", expires=timezone.now())
        cleanup_expired()
        self.assertEqual(User.objects.filter(username__startswith="expired").count(), 1)
        cleanup_expired()
        self.assertEqual(list(User.objects.values_list("username", flat=True)), ["retained"])
        self.assertFalse(Session.objects.exists())
        self.assertFalse(ThrottleCache.objects.exists())

    def test_methods_json_and_anonymous_private_mutations(self):
        self.assertEqual(self.client.get(AUTH + "signup/").status_code, 405)
        self.assertEqual(
            self.client.post(
                AUTH + "signup/", data="[]", content_type="application/json"
            ).status_code,
            400,
        )
        self.assertEqual(post(self.client, "change-password").status_code, 401)
        self.assertEqual(
            self.client.delete(
                AUTH + "account/", data={}, content_type="application/json"
            ).status_code,
            401,
        )
        self.assertEqual(self.client.post(AUTH + "signup/", data={}).status_code, 400)

    def test_deeply_nested_bounded_json_is_a_json_error_not_a_server_error(self):
        client = Client(enforce_csrf_checks=True)
        token = client.get(AUTH + "csrf/").json()["csrf_token"]
        body = "[" * 12000 + "0" + "]" * 12000
        self.assertLess(len(body), 128 * 1024)
        response = client.post(
            AUTH + "signup/", data=body, content_type="application/json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_request")
        self.assertFalse(User.objects.exists())

    def test_oversized_json_integer_is_a_json_error_not_a_server_error(self):
        client = Client(enforce_csrf_checks=True)
        token = client.get(AUTH + "csrf/").json()["csrf_token"]
        body = '{"username":' + "1" * 5000 + "}"
        response = client.post(
            AUTH + "signup/", data=body, content_type="application/json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_request")
        self.assertFalse(User.objects.exists())

    def test_unpaired_surrogates_are_rejected_before_password_hashing(self):
        make_user()
        for invalid in ["\ud800" * 16, "\udfff" * 16]:
            with self.subTest(codepoint=ord(invalid[0])):
                cache.clear()
                anonymous = Client()
                self.assertEqual(
                    self.signup(anonymous, name="bob", password=invalid).status_code, 400
                )
                self.assertEqual(
                    self.signin(anonymous, name="unknown", password=invalid).status_code, 401
                )
                self.assertEqual(self.signin(anonymous, password=invalid).status_code, 401)
                self.assertEqual(self.signin(anonymous).status_code, 200)
                self.assertEqual(
                    post(
                        anonymous,
                        "change-password",
                        {"current_password": PASSWORD, "password": invalid},
                    ).status_code,
                    400,
                )
                self.assertEqual(
                    post(
                        anonymous,
                        "change-password",
                        {"current_password": invalid, "password": NEXT_PASSWORD},
                    ).status_code,
                    400,
                )
                deleted = anonymous.delete(
                    AUTH + "account/",
                    data={"current_password": invalid, "confirm": True},
                    content_type="application/json",
                )
                self.assertEqual(deleted.status_code, 400)
                self.assertEqual(User.objects.count(), 1)
                self.assertTrue(User.objects.get().check_password(PASSWORD))


class AdmissionRaceTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        AdmissionPool.objects.get_or_create(name="registered")

    @override_settings(REGISTERED_ACCOUNT_LIMIT=1)
    def test_parallel_admission_cannot_overfill_pool(self):
        barrier = Barrier(2)

        def register(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return post(
                    Client(REMOTE_ADDR=f"192.0.2.{index}"),
                    "signup",
                    {"username": f"race_{index}", "password": PASSWORD},
                ).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as workers:
            statuses = list(workers.map(register, [1, 2]))
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(User.objects.count(), 1)

    def test_cleanup_skips_locked_user_then_rechecks_renewal(self):
        user = make_user()
        User.objects.filter(pk=user.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)

            def cleanup():
                close_old_connections()
                try:
                    return cleanup_expired()
                finally:
                    close_old_connections()

            with ThreadPoolExecutor(max_workers=1) as workers:
                self.assertEqual(workers.submit(cleanup).result(timeout=10), 0)
            User.objects.filter(pk=user.pk).update(expires_at=timezone.now() + timedelta(days=30))
        cleanup_expired()
        self.assertTrue(User.objects.filter(pk=user.pk).exists())


class ClientIdentityTests(TestCase):
    def identity(self, **extra):
        request = RequestFactory().get("/", REMOTE_ADDR="192.0.2.1", **extra)
        TrustedProxyMiddleware(lambda request: None)(request)
        return request.client_ip

    def test_local_forwarding_headers_cannot_change_identity(self):
        self.assertEqual(
            self.identity(
                HTTP_X_FORWARDED_FOR="198.51.100.8", HTTP_CF_CONNECTING_IP="198.51.100.9"
            ),
            "192.0.2.1",
        )

    @override_settings(PRODUCTION=True, RENDER_HTTPS_ONLY=True)
    def test_render_uses_only_single_overwritten_edge_header(self):
        self.assertEqual(
            self.identity(HTTP_X_FORWARDED_FOR="198.51.100.8", HTTP_CF_CONNECTING_IP="203.0.113.9"),
            "203.0.113.9",
        )
        for header in ["", "spoof", "203.0.113.9,198.51.100.8"]:
            self.assertEqual(self.identity(HTTP_CF_CONNECTING_IP=header), "0.0.0.0")
