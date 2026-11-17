import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from accounts.models import User
from accounts.session_access import locked_user
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from .content import EMPTY_DOCUMENT
from .models import Note

URL = "/api/notes/"


def document(text):
    return {
        "type": "doc",
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


def make_user(name):
    return User.objects.create_user(
        username=name,
        password="Fictional moss river candle 729!",
        expires_at=timezone.now() + timedelta(days=30),
    )


def authenticated_client(user, csrf=False):
    client = Client(enforce_csrf_checks=csrf)
    client.force_login(user, backend="accounts.backends.ActiveAccountBackend")
    session = client.session
    session["absolute_expiry"] = (timezone.now() + timedelta(hours=12)).timestamp()
    session.save()
    return client


def create(client, data=None, **extra):
    return client.post(
        URL, data={} if data is None else data, content_type="application/json", **extra
    )


def update(client, note_id, data, etag=None, **extra):
    if etag is not None:
        extra["HTTP_IF_MATCH"] = etag
    return client.patch(f"{URL}{note_id}/", data=data, content_type="application/json", **extra)


class NoteTests(TestCase):
    def setUp(self):
        self.alice = make_user("alice")
        self.bob = make_user("bob")
        self.a = authenticated_client(self.alice)
        self.b = authenticated_client(self.bob)

    def test_defaults_detail_summary_and_empty_display_title(self):
        response = create(self.a)
        self.assertEqual(response.status_code, 201)
        value = response.json()
        self.assertEqual(value["content"], EMPTY_DOCUMENT)
        self.assertEqual(value["title"], "Untitled note")
        self.assertEqual(value["version"], 1)
        self.assertIsNone(value["folder"])
        self.assertEqual(response["ETag"], f'"{value["id"]}:1"')
        self.assertEqual(response["Cache-Control"], "no-store, no-transform")
        fetched = self.a.get(f"{URL}{value['id']}/")
        self.assertEqual(fetched.json(), value)
        self.assertEqual(fetched["ETag"], response["ETag"])
        self.assertEqual(fetched["Cache-Control"], "no-store, no-transform")
        summary = self.a.get(URL).json()["notes"][0]
        self.assertEqual(summary["preview"], "")
        self.assertNotIn("content", summary)
        self.assertNotIn("plain_text", summary)
        changed = update(self.a, value["id"], {"title": ""}, response["ETag"])
        self.assertEqual(changed.json()["title"], "Untitled note")
        self.assertEqual(changed.json()["content"], EMPTY_DOCUMENT)
        self.assertEqual(Note.objects.get().title, "")

    def test_search_is_owner_scoped_title_or_body_and_lists_omit_bodies(self):
        one = create(self.a, {"title": "Mountain", "content": document("x" * 200)}).json()
        two = create(self.a, {"title": "Lake", "content": document("secret Lantern")}).json()
        create(self.b, {"title": "Mountain", "content": document("secret Lantern")})
        self.assertEqual(
            [n["id"] for n in self.a.get(URL + "?q=MOUNTAIN").json()["notes"]], [one["id"]]
        )
        self.assertEqual(
            [n["id"] for n in self.a.get(URL + "?q=lantern").json()["notes"]], [two["id"]]
        )
        self.assertEqual(len(self.a.get(URL).json()["notes"][1]["preview"]), 160)
        self.assertEqual(len(self.b.get(URL + "?q=secret").json()["notes"]), 1)
        Note.objects.filter(pk=two["id"]).update(trashed_at=timezone.now())
        self.assertEqual(self.a.get(URL + "?q=lantern").json()["notes"], [])
        self.assertEqual(self.a.get(URL + "?view=trash").json()["notes"][0]["id"], two["id"])

    def test_ownership_resolved_before_preconditions_and_body_validation(self):
        own = create(self.a, {"title": "Private"})
        note_id = own.json()["id"]
        missing = str(uuid.uuid4())
        for client in [self.a, self.b]:
            for extra in [{}, {"HTTP_IF_MATCH": "malformed"}]:
                absent = client.patch(
                    f"{URL}{missing}/", data="{{bad", content_type="application/json", **extra
                )
                foreign = self.b.patch(
                    f"{URL}{note_id}/", data="{{bad", content_type="application/json", **extra
                )
                self.assertEqual(absent.status_code, 404)
                self.assertEqual(foreign.status_code, 404)
                self.assertEqual(absent.json(), foreign.json())
        self.assertEqual(self.b.get(f"{URL}{note_id}/").status_code, 404)
        self.assertEqual(self.b.get(URL + "?q=Private").json()["notes"], [])
        self.assertEqual(Note.objects.get().version, 1)

    def test_conditional_edits_do_not_overwrite_newer_content(self):
        original = create(self.a, {"title": "First", "content": document("Original")})
        note_id, tag = original.json()["id"], original["ETag"]
        self.assertEqual(update(self.a, note_id, {"title": "No tag"}).status_code, 428)
        for malformed in ["*", "W/" + tag, tag + ", " + tag, '"wrong:1"', ""]:
            self.assertEqual(update(self.a, note_id, {}, malformed).status_code, 412)
        saved = update(self.a, note_id, {"content": document("Saved")}, tag)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["title"], "First")
        self.assertEqual(saved.json()["version"], 2)
        self.assertEqual(saved["ETag"], f'"{note_id}:2"')
        self.assertEqual(update(self.a, note_id, {"title": "Lost"}, tag).status_code, 412)
        note = Note.objects.get()
        self.assertEqual((note.title, note.plain_text, note.version), ("First", "Saved", 2))

    def test_invalid_writes_leave_content_version_and_timestamps_unchanged(self):
        original = create(self.a, {"content": document("Original")})
        note_id, tag = original.json()["id"], original["ETag"]
        bad_content = [
            None,
            {},
            {"type": "html"},
            document("x" * 10001),
            {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": "Link",
                                "marks": [
                                    {"type": "link", "attrs": {"href": "javascript:alert(1)"}}
                                ],
                            }
                        ],
                    }
                ],
            },
        ]
        bad_data = [{"content": value} for value in bad_content]
        bad_data += [
            {"title": None},
            {"title": "x" * 201},
            {"title": "\ud800"},
            {"title": "Null\x00character"},
            {"folder": str(uuid.uuid4())},
            {"version": 22},
            {"owner": self.bob.pk},
            {"plain_text": "Injected"},
            {"trashed_at": None},
        ]
        for payload in bad_data:
            with self.subTest(payload=repr(payload)[:100]):
                self.assertEqual(update(self.a, note_id, payload, tag).status_code, 400)
                self.assertEqual(self.a.get(f"{URL}{note_id}/").json(), original.json())
        self.assertEqual(update(self.a, note_id, {"folder": None}, tag).status_code, 200)

    def test_list_bound_and_uuid_tie_break(self):
        notes = [Note(owner=self.alice) for _ in range(26)]
        Note.objects.bulk_create(notes)
        Note.objects.filter(owner=self.alice).update(updated_at=timezone.now())
        summaries = self.a.get(URL).json()["notes"]
        self.assertEqual(len(summaries), 25)
        self.assertEqual(
            [value["id"] for value in summaries], sorted(str(note.pk) for note in notes)[:25]
        )

    def test_mutations_recheck_expiry_and_password_after_middleware(self):
        original = create(self.a)
        note_id, tag = original.json()["id"], original["ETag"]
        for invalidate in ["expiry", "password"]:
            self.alice.expires_at = timezone.now() + timedelta(days=30)
            self.alice.set_password("New valid session password 358!")
            self.alice.save()
            client = authenticated_client(self.alice)

            def recheck(request):
                if invalidate == "expiry":
                    User.objects.filter(pk=self.alice.pk).update(expires_at=timezone.now())
                else:
                    user = User.objects.get(pk=self.alice.pk)
                    user.set_password("Changed during the request 294!")
                    user.save(update_fields=["password"])
                return locked_user(request)

            with patch("notes.views.locked_user", side_effect=recheck):
                self.assertEqual(update(client, note_id, {"title": "Denied"}, tag).status_code, 401)
            self.assertEqual(Note.objects.get().version, 1)

    def test_authentication_expiry_password_invalidation_and_csrf(self):
        response = create(self.a)
        note_id, tag = response.json()["id"], response["ETag"]
        for client in [Client(), authenticated_client(self.alice)]:
            if client.cookies:
                session = client.session
                session["absolute_expiry"] = timezone.now().timestamp() - 1
                session.save()
            self.assertEqual(client.get(URL).status_code, 401)
            self.assertEqual(create(client).status_code, 401)
            self.assertEqual(client.get(f"{URL}{note_id}/").status_code, 401)
            self.assertEqual(update(client, note_id, {}, tag).status_code, 401)
        secured = authenticated_client(self.alice, csrf=True)
        self.assertEqual(create(secured).status_code, 403)
        self.assertEqual(update(secured, note_id, {}, tag).status_code, 403)
        anonymous = Client(enforce_csrf_checks=True)
        self.assertEqual(create(anonymous).json()["code"], "csrf_failed")
        token = secured.get("/api/auth/csrf/").json()["csrf_token"]
        self.assertEqual(create(secured, HTTP_X_CSRFTOKEN=token).status_code, 201)
        self.alice.set_password("Different password invalidates sessions 283!")
        self.alice.save(update_fields=["password"])
        self.assertEqual(self.a.get(URL).status_code, 401)
        self.a = authenticated_client(self.alice)
        User.objects.filter(pk=self.alice.pk).update(expires_at=timezone.now())
        self.assertEqual(self.a.get(URL).status_code, 401)

    def test_quota_includes_trash_and_account_deletion_cascades(self):
        Note.objects.bulk_create([Note(owner=self.alice) for _ in range(25)])
        Note.objects.filter(owner=self.alice).update(trashed_at=timezone.now())
        self.assertEqual(create(self.a).status_code, 409)
        self.assertEqual(create(self.a).json()["code"], "note_quota")
        self.assertEqual(create(self.b).status_code, 201)
        self.alice.delete()
        self.assertEqual(Note.objects.count(), 1)

    def test_request_query_method_limits_and_trashed_read_only(self):
        response = create(self.a)
        note_id, tag = response.json()["id"], response["ETag"]
        for query in ["?q=" + "x" * 201, "?view=other", "?folder=null", "?page=1", "?q=a&q=b"]:
            self.assertEqual(self.a.get(URL + query).status_code, 400)
        for raw in [
            "[]",
            "{broken",
            '{"title":' + "1" * 5000 + "}",
            "[" * 12000 + "0" + "]" * 12000,
            '{"title":"' + "x" * (128 * 1024) + '"}',
        ]:
            self.assertEqual(
                self.a.post(URL, data=raw, content_type="application/json").status_code, 400
            )
        self.assertEqual(self.a.delete(f"{URL}{note_id}/").status_code, 405)
        self.assertEqual(self.a.put(URL, data={}, content_type="application/json").status_code, 405)
        self.assertEqual(self.a.post(URL, data={}).status_code, 400)
        Note.objects.filter(pk=note_id).update(trashed_at=timezone.now())
        self.assertEqual(update(self.a, note_id, {"title": "Trashed"}, tag).status_code, 409)
        self.assertEqual(self.a.get(f"{URL}{note_id}/").status_code, 200)


class NoteRaceTests(TransactionTestCase):
    def setUp(self):
        self.user = make_user("race_user")
        self.client = authenticated_client(self.user)

    def parallel(self, action):
        barrier = Barrier(2)
        cookies = self.client.cookies.copy()

        def run(index):
            close_old_connections()
            try:
                client = Client()
                client.cookies = cookies.copy()
                barrier.wait(timeout=10)
                return action(client, index)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as workers:
            return list(workers.map(run, [1, 2]))

    def test_concurrent_creation_cannot_overfill_quota(self):
        Note.objects.bulk_create([Note(owner=self.user) for _ in range(24)])
        statuses = self.parallel(lambda client, i: create(client, {"title": str(i)}).status_code)
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(Note.objects.filter(owner=self.user).count(), 25)

    def test_same_etag_concurrent_patch_has_exactly_one_winner(self):
        original = create(self.client)
        note_id, tag = original.json()["id"], original["ETag"]
        statuses = self.parallel(
            lambda client, i: update(client, note_id, {"title": f"Writer {i}"}, tag).status_code
        )
        self.assertEqual(sorted(statuses), [200, 412])
        note = Note.objects.get()
        self.assertEqual(note.version, 2)
        self.assertIn(note.title, {"Writer 1", "Writer 2"})
