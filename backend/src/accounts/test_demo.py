from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import close_old_connections, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from notes.models import Folder, Note

from .cleanup import cleanup_expired
from .models import AdmissionPool, User
from .tests import AUTH, NEXT_PASSWORD, PASSWORD, make_user, post
from .views import start_session


class DemoTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_creation_seeds_private_searchable_data_and_retry_keeps_deadline(self):
        now = timezone.now()
        with patch("django.utils.timezone.now", return_value=now):
            created = post(self.client, "demo")
        self.assertEqual(created.status_code, 201)
        session = created.json()
        self.assertEqual(session["user"]["account_type"], "guest")
        user = User.objects.get(username=session["user"]["username"])
        self.assertTrue(user.is_guest)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.expires_at, now + timedelta(hours=24))
        self.assertEqual(session["session_expires_at"], session["user"]["expires_at"])
        self.assertEqual(self.client.session["absolute_expiry"], user.expires_at.timestamp())
        self.assertEqual(Folder.objects.filter(owner=user).count(), 2)
        self.assertEqual(Note.objects.filter(owner=user, folder__owner=user).count(), 3)
        result = self.client.get("/api/notes/?q=seabirds").json()["notes"]
        self.assertEqual([note["title"] for note in result], ["Coastal walk"])
        original_key = self.client.session.session_key
        with patch("django.utils.timezone.now", return_value=now + timedelta(hours=23)):
            for _ in range(3):
                response = post(self.client, "demo")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), session)
                self.assertEqual(self.client.session.session_key, original_key)
        self.assertEqual(Note.objects.filter(owner=user).count(), 3)

    def test_guest_csrf_and_registered_account_coexistence(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(post(client, "demo").status_code, 403)
        csrf = client.get(AUTH + "csrf/").json()["csrf_token"]
        created = post(client, "demo", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(post(client, "demo/end").status_code, 403)
        self.assertEqual(post(client, "demo/end", HTTP_X_CSRFTOKEN=csrf).status_code, 403)
        registered = Client()
        signed_up = post(registered, "signup", {"username": "registered", "password": PASSWORD})
        self.assertEqual(signed_up.status_code, 201)
        self.assertEqual(post(registered, "demo").json()["code"], "already_signed_in")
        self.assertEqual(post(registered, "demo/end").status_code, 403)
        self.assertEqual(registered.get(AUTH + "session/").json(), signed_up.json())

    def test_end_only_current_guest_and_registered_mutations_are_unavailable(self):
        first = post(self.client, "demo").json()["user"]["username"]
        other = Client()
        second = post(other, "demo").json()["user"]["username"]
        user = User.objects.get(username=first)
        second_user = User.objects.get(username=second)
        note = Note.objects.filter(owner=user).first()
        self.assertEqual(other.get(f"/api/notes/{note.pk}/").status_code, 404)
        self.assertEqual(post(self.client, "demo/end", {"username": second}).status_code, 409)
        self.assertEqual(
            post(
                self.client,
                "change-password",
                {
                    "current_password": PASSWORD,
                    "password": NEXT_PASSWORD,
                },
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.delete(
                AUTH + "account/",
                {"confirm": True, "current_password": PASSWORD},
                content_type="application/json",
            ).status_code,
            401,
        )
        key = self.client.session.session_key
        self.assertEqual(post(self.client, "demo/end").json(), {"authenticated": False})
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertFalse(Folder.objects.filter(owner=user).exists())
        self.assertFalse(Note.objects.filter(owner=user).exists())
        self.assertFalse(Session.objects.filter(pk=key).exists())
        self.assertEqual(Note.objects.filter(owner=second_user).count(), 3)
        self.assertTrue(other.get(AUTH + "session/").json()["authenticated"])

    def test_logout_leaves_workspace_for_expiry_cleanup(self):
        created = post(self.client, "demo").json()
        user = User.objects.get(username=created["user"]["username"])
        self.assertEqual(post(self.client, "logout").json(), {"authenticated": False})
        self.assertTrue(User.objects.filter(pk=user.pk).exists())
        self.assertEqual(Note.objects.filter(owner=user).count(), 3)
        response = post(self.client, "login", {"username": user.username, "password": PASSWORD})
        self.assertEqual(response.status_code, 401)
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())

    @override_settings(GUEST_ACCOUNT_LIMIT=1, REGISTERED_ACCOUNT_LIMIT=1)
    def test_capacity_and_expiry_before_delayed_cleanup(self):
        make_user("registered")
        now = timezone.now()
        with patch("django.utils.timezone.now", return_value=now):
            created = post(self.client, "demo")
            denied = post(Client(), "demo")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(denied.json()["code"], "guest_capacity")
        user = User.objects.get(username=created.json()["user"]["username"])
        with patch("django.utils.timezone.now", return_value=now + timedelta(hours=24)):
            self.assertEqual(self.client.get("/api/notes/").status_code, 401)
            self.assertEqual(
                post(
                    self.client, "login", {"username": user.username, "password": PASSWORD}
                ).status_code,
                401,
            )
            self.assertTrue(User.objects.filter(pk=user.pk).exists())
            with patch("accounts.views.cleanup_expired"):
                next_guest = post(Client(REMOTE_ADDR="192.0.2.5"), "demo")
            self.assertEqual(next_guest.status_code, 201)
            self.assertNotEqual(next_guest.json()["user"]["username"], user.username)
            cleanup_expired()
            self.assertFalse(User.objects.filter(pk=user.pk).exists())
            self.assertFalse(Note.objects.filter(owner=user).exists())
            self.assertFalse(Folder.objects.filter(owner=user).exists())
            self.assertEqual(cleanup_expired(), 0)

    def test_anonymous_creation_throttle_and_retry_after(self):
        for _ in range(2):
            self.assertEqual(post(Client(), "demo").status_code, 201)
        limited = post(Client(), "demo")
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited["Retry-After"]), 0)

    def test_session_failure_rolls_back_workspace_and_session(self):
        def fail_after_session(request, user):
            start_session(request, user)
            request.session.save()
            raise RuntimeError("Injected session failure")

        with patch("accounts.views.start_session", side_effect=fail_after_session):
            response = post(Client(raise_request_exception=False), "demo")
        self.assertEqual(response.status_code, 500)
        self.assertFalse(User.objects.exists())
        self.assertFalse(Folder.objects.exists())
        self.assertFalse(Note.objects.exists())
        self.assertFalse(Session.objects.exists())


class DemoRaceTests(TransactionTestCase):
    @override_settings(GUEST_ACCOUNT_LIMIT=1)
    def test_parallel_demo_creation_cannot_overfill_pool(self):
        cache.clear()
        AdmissionPool.objects.get_or_create(name="guest")
        barrier = Barrier(2)

        def start_demo(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return post(Client(REMOTE_ADDR=f"192.0.2.{index}"), "demo").status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as workers:
            statuses = list(workers.map(start_demo, [1, 2]))
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(User.objects.filter(is_guest=True).count(), 1)
        self.assertEqual(Folder.objects.count(), 2)
        self.assertEqual(Note.objects.count(), 3)

    def test_cleanup_can_skip_a_locked_expired_guest_and_remove_it_later(self):
        AdmissionPool.objects.get_or_create(name="guest")
        user = make_user("demo_expired", is_guest=True)
        Folder.objects.create(owner=user, name="Fictional")
        Note.objects.create(owner=user, title="Fictional")
        User.objects.filter(pk=user.pk).update(expires_at=timezone.now())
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
        cleanup_expired()
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertFalse(Note.objects.filter(owner=user).exists())
        self.assertFalse(Folder.objects.filter(owner=user).exists())
        self.assertEqual(cleanup_expired(), 0)
