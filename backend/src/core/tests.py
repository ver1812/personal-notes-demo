import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone


class SkeletonTests(TestCase):
    def test_health_is_minimal_json(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_unknown_api_paths_return_json(self):
        for route in ["/api", "/api/missing/", "/api/auth/missing/"]:
            response = self.client.get(route)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json(), {"detail": "Not found."})
            response = Client(enforce_csrf_checks=True).post(route, {})
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json(), {"detail": "Not found."})

    def test_only_recognised_spa_paths_get_entry_document(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text('<div id="root"></div>')
            with override_settings(SPA_ROOT=root):
                for route in [
                    "/",
                    "/workspace/notes",
                    "/workspace/favourites",
                    "/workspace/trash",
                    "/workspace/settings",
                ]:
                    response = self.client.get(route)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b'id="root"', b"".join(response.streaming_content))
        for route in ["/assets/missing.js", "/static/missing.css", "/unknown", "/workspace/nope"]:
            self.assertEqual(self.client.get(route).status_code, 404)

    def test_custom_user_persists_normalised_username_and_expiry(self):
        expiry = timezone.now() + timedelta(days=30)
        user = get_user_model().objects.create(username="Fixture_User", expires_at=expiry)
        user.refresh_from_db()
        self.assertEqual(user.username, "fixture_user")
        self.assertEqual(user.expires_at, expiry)
        self.assertFalse(user.is_guest)
        with self.assertRaises(IntegrityError), transaction.atomic():
            get_user_model().objects.create(username="FIXTURE_USER", expires_at=expiry)
