import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from accounts.models import User
from accounts.session_access import locked_user
from django.db import close_old_connections, connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from .content import EMPTY_DOCUMENT
from .models import Folder, Note

URL = "/api/notes/"
FOLDERS = "/api/folders/"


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


def create_folder(client, name):
    return client.post(FOLDERS, data={"name": name}, content_type="application/json")


def lifecycle(client, note_id, action, etag=None):
    headers = {} if etag is None else {"HTTP_IF_MATCH": etag}
    if action == "delete":
        return client.delete(f"{URL}{note_id}/", **headers)
    return client.post(
        f"{URL}{note_id}/{action}/", data={}, content_type="application/json", **headers
    )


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
        self.assertIs(value["is_favourite"], False)
        self.assertEqual(response["ETag"], f'"{value["id"]}:1"')
        self.assertEqual(response["Cache-Control"], "no-store, no-transform")
        fetched = self.a.get(f"{URL}{value['id']}/")
        self.assertEqual(fetched.json(), value)
        self.assertEqual(fetched["ETag"], response["ETag"])
        self.assertEqual(fetched["Cache-Control"], "no-store, no-transform")
        summary = self.a.get(URL).json()["notes"][0]
        self.assertEqual(summary["preview"], "")
        self.assertIs(summary["is_favourite"], False)
        self.assertNotIn("content", summary)
        self.assertNotIn("plain_text", summary)
        changed = update(self.a, value["id"], {"title": ""}, response["ETag"])
        self.assertEqual(changed.json()["title"], "Untitled note")
        self.assertEqual(changed.json()["content"], EMPTY_DOCUMENT)
        self.assertEqual(Note.objects.get().title, "")

    def test_favourite_patch_validates_boolean_and_current_revision(self):
        folder = create_folder(self.a, "Travel").json()["id"]
        original = create(
            self.a, {"title": "Lake", "content": document("Lantern"), "folder": folder}
        )
        note_id, tag = original.json()["id"], original["ETag"]
        self.assertEqual(create(self.a, {"is_favourite": True}).status_code, 400)
        self.assertEqual(update(self.b, note_id, {"is_favourite": True}, tag).status_code, 404)
        self.assertEqual(update(self.a, note_id, {"is_favourite": True}).status_code, 428)
        secured = authenticated_client(self.alice, csrf=True)
        self.assertEqual(update(secured, note_id, {"is_favourite": True}, tag).status_code, 403)
        for invalid in [None, 0, 1, "true", [], {}]:
            with self.subTest(invalid=invalid):
                rejected = update(self.a, note_id, {"is_favourite": invalid}, tag)
                self.assertEqual(rejected.status_code, 400)
                self.assertIn("is_favourite", rejected.json()["fields"])
        starred = update(self.a, note_id, {"is_favourite": True}, tag)
        self.assertEqual(starred.status_code, 200)
        self.assertEqual(starred["ETag"], f'"{note_id}:2"')
        self.assertIs(starred.json()["is_favourite"], True)
        self.assertGreater(starred.json()["updated_at"], original.json()["updated_at"])
        for field in ["title", "content", "folder", "created_at"]:
            self.assertEqual(starred.json()[field], original.json()[field])
        self.assertEqual(update(self.a, note_id, {"is_favourite": False}, tag).status_code, 412)
        self.assertEqual(self.a.get(f"{URL}{note_id}/").json(), starred.json())
        unstarred = update(self.a, note_id, {"is_favourite": False}, starred["ETag"])
        self.assertEqual(unstarred.status_code, 200)
        self.assertEqual(unstarred["ETag"], f'"{note_id}:3"')
        self.assertIs(unstarred.json()["is_favourite"], False)
        self.assertEqual(self.a.get(URL + "?view=favourites").json()["notes"], [])

    def test_favourites_list_composes_owner_search_folder_order_and_lifecycle(self):
        folder = create_folder(self.a, "Travel").json()["id"]
        foreign_folder = create_folder(self.b, "Private").json()["id"]
        lake = create(self.a, {"title": "Lakeside", "folder": folder})
        lake_id = lake.json()["id"]
        lake = update(self.a, lake_id, {"is_favourite": True}, lake["ETag"])
        hill = create(self.a, {"title": "Hill", "content": document("Northern lantern")})
        hill_id = hill.json()["id"]
        update(self.a, hill_id, {"is_favourite": True}, hill["ETag"])
        create(self.a, {"title": "Another lake", "folder": folder})
        other = create(self.b, {"title": "Lakeside", "folder": foreign_folder})
        update(self.b, other.json()["id"], {"is_favourite": True}, other["ETag"])

        def favourites(**filters):
            response = self.a.get(URL, data={"view": "favourites", **filters})
            self.assertEqual(response.status_code, 200)
            summaries = response.json()["notes"]
            for summary in summaries:
                self.assertIs(summary["is_favourite"], True)
                self.assertNotIn("content", summary)
            return [summary["id"] for summary in summaries]

        self.assertEqual(favourites(), [hill_id, lake_id])
        self.assertEqual(favourites(q="LAKE"), [lake_id])
        self.assertEqual(favourites(q="lantern"), [hill_id])
        self.assertEqual(favourites(q="lake", folder=folder), [lake_id])
        self.assertEqual(favourites(q="lake", folder="none"), [])
        self.assertEqual(favourites(folder="none"), [hill_id])
        self.assertEqual(
            self.a.get(URL, data={"view": "favourites", "folder": foreign_folder}).status_code, 404
        )
        self.assertIn(lake_id, [note["id"] for note in self.a.get(URL).json()["notes"]])
        self.assertIn(
            lake_id, [note["id"] for note in self.a.get(URL, {"folder": folder}).json()["notes"]]
        )
        moved = update(self.a, lake_id, {"folder": None}, lake["ETag"])
        self.assertIs(moved.json()["is_favourite"], True)
        self.assertEqual(favourites(folder=folder), [])
        self.assertEqual(favourites(folder="none"), [lake_id, hill_id])
        trashed = lifecycle(self.a, lake_id, "trash", moved["ETag"])
        self.assertIs(trashed.json()["is_favourite"], True)
        self.assertEqual(favourites(), [hill_id])
        trash_summary = self.a.get(URL, {"view": "trash"}).json()["notes"][0]
        self.assertIs(trash_summary["is_favourite"], True)
        restored = lifecycle(self.a, lake_id, "restore", trashed["ETag"])
        self.assertIs(restored.json()["is_favourite"], True)
        self.assertEqual(favourites(), [lake_id, hill_id])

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
            {"folder": "invalid folder UUID"},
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
        self.assertEqual(self.a.delete(f"{URL}{note_id}/").status_code, 428)
        self.assertEqual(self.a.put(URL, data={}, content_type="application/json").status_code, 405)
        self.assertEqual(self.a.post(URL, data={}).status_code, 400)
        Note.objects.filter(pk=note_id).update(trashed_at=timezone.now())
        self.assertEqual(update(self.a, note_id, {"title": "Trashed"}, tag).status_code, 409)
        self.assertEqual(self.a.get(f"{URL}{note_id}/").status_code, 200)

    def test_folder_crud_validates_names_and_keeps_ownership_private(self):
        for name in [" ", "x" * 61, "null\x00character", "\ud800", None]:
            self.assertEqual(create_folder(self.a, name).status_code, 400)
        first = create_folder(self.a, "  Travel  ")
        self.assertEqual(first.status_code, 201)
        folder = first.json()
        self.assertEqual(folder["name"], "Travel")
        self.assertEqual(create_folder(self.a, "TRAVEL").status_code, 409)
        self.assertEqual(create_folder(self.b, "TRAVEL").status_code, 201)
        self.assertEqual(self.a.get(FOLDERS).json(), {"folders": [folder]})
        path = f"{FOLDERS}{folder['id']}/"
        missing = self.b.delete(f"{FOLDERS}{uuid.uuid4()}/")
        foreign = self.b.delete(path)
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(foreign.json(), missing.json())
        self.assertEqual(
            self.b.patch(path, data="bad", content_type="application/json").status_code, 404
        )
        create_folder(self.a, "Work")
        for name, status in [(" work ", 409), ("TRAVEL", 200), (" Projects ", 200)]:
            response = self.a.patch(path, data={"name": name}, content_type="application/json")
            self.assertEqual(response.status_code, status)
        self.assertEqual(response.json()["name"], "Projects")
        self.alice.delete()
        self.assertEqual(Folder.objects.count(), 1)

    def test_folder_deletion_unfiles_active_and_trashed_notes_and_advances_etags(self):
        folder = create_folder(self.a, "Travel").json()["id"]
        content = document("Original northern lantern")
        content["content"][0]["content"][0]["marks"] = [{"type": "bold"}]
        original = create(self.a, {"content": content})
        note_id = original.json()["id"]
        moved = update(self.a, note_id, {"folder": folder}, original["ETag"])
        self.assertEqual(moved.json()["folder"], folder)
        active = create(self.a, {"folder": folder})
        active_id = active.json()["id"]
        trash = lifecycle(self.a, note_id, "trash", moved["ETag"])
        self.assertEqual(trash.json()["folder"], folder)
        self.assertEqual(self.a.get(URL + "?q=lantern").json()["notes"], [])
        trash_query = URL + f"?view=trash&folder={folder}&q=LANTERN"
        self.assertEqual(self.a.get(trash_query).json()["notes"][0]["id"], note_id)
        self.assertEqual(self.a.delete(f"{FOLDERS}{folder}/").status_code, 204)
        self.assertEqual(self.a.get(trash_query).status_code, 404)
        self.assertEqual(
            update(self.a, active_id, {"title": "stale"}, active["ETag"]).status_code, 412
        )
        self.assertEqual(lifecycle(self.a, note_id, "restore", trash["ETag"]).status_code, 412)
        unfiled = self.a.get(f"{URL}{note_id}/")
        self.assertIsNone(unfiled.json()["folder"])
        self.assertEqual(unfiled.json()["version"], trash.json()["version"] + 1)
        restored = lifecycle(self.a, note_id, "restore", unfiled["ETag"])
        self.assertEqual(restored.json()["content"], content)
        self.assertIsNone(restored.json()["trashed_at"])
        self.assertEqual(
            self.a.get(URL + "?folder=none&q=lantern").json()["notes"][0]["id"], note_id
        )
        active_unfiled = self.a.get(f"{URL}{active_id}/").json()
        self.assertIsNone(active_unfiled["folder"])
        self.assertEqual(active_unfiled["version"], active.json()["version"] + 1)

    def test_folder_assignment_and_note_lifecycle_reject_foreign_ids(self):
        foreign = create_folder(self.b, "Private folder").json()["id"]
        missing = str(uuid.uuid4())
        original = create(self.a)
        note_id = original.json()["id"]
        for folder_id in [foreign, missing]:
            self.assertEqual(create(self.a, {"folder": folder_id}).status_code, 404)
            self.assertEqual(
                update(self.a, note_id, {"folder": folder_id}, original["ETag"]).status_code, 404
            )
            self.assertEqual(self.a.get(URL + f"?folder={folder_id}").status_code, 404)
        trashed = lifecycle(self.a, note_id, "trash", original["ETag"])
        for action in ["trash", "restore", "delete"]:
            for tag in [None, trashed["ETag"]]:
                denied = lifecycle(self.b, note_id, action, tag)
                absent = lifecycle(self.b, missing, action, tag)
                self.assertEqual(denied.status_code, 404)
                self.assertEqual(denied.json(), absent.json())
        self.assertEqual(self.a.get(f"{URL}{note_id}/")["ETag"], trashed["ETag"])

    def test_only_permanent_deletion_frees_a_note_slot(self):
        folder_id = create_folder(self.a, "Travel").json()["id"]
        original = create(self.a, {"folder": folder_id})
        note_id, tag = original.json()["id"], original["ETag"]
        Note.objects.bulk_create([Note(owner=self.alice) for _ in range(24)])
        self.assertEqual(lifecycle(self.a, note_id, "delete", tag).status_code, 409)
        self.assertEqual(lifecycle(self.a, note_id, "trash").status_code, 428)
        trashed = lifecycle(self.a, note_id, "trash", tag)
        current_tag = trashed["ETag"]
        self.assertEqual(lifecycle(self.a, note_id, "restore", tag).status_code, 412)
        self.assertEqual(update(self.a, note_id, {"folder": None}, current_tag).status_code, 409)
        restored = lifecycle(self.a, note_id, "restore", current_tag)
        self.assertEqual(restored.json()["folder"], folder_id)
        trashed_again = lifecycle(self.a, note_id, "trash", restored["ETag"])
        self.assertEqual(create(self.a).json()["code"], "note_quota")
        self.a.delete(f"{FOLDERS}{folder_id}/")
        self.assertEqual(create(self.a).json()["code"], "note_quota")
        self.assertEqual(
            lifecycle(self.a, note_id, "delete", trashed_again["ETag"]).status_code, 412
        )
        current = self.a.get(f"{URL}{note_id}/")
        deleted = lifecycle(self.a, note_id, "delete", current["ETag"])
        self.assertEqual(deleted.status_code, 204)
        self.assertNotIn("ETag", deleted)
        self.assertEqual(self.a.get(f"{URL}{note_id}/").status_code, 404)
        self.assertEqual(create(self.a).status_code, 201)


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

    def test_concurrent_folder_creation_cannot_overfill_quota(self):
        Folder.objects.bulk_create([Folder(owner=self.user, name=str(i)) for i in range(9)])
        statuses = self.parallel(lambda client, i: create_folder(client, f"Folder {i}").status_code)
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(Folder.objects.filter(owner=self.user).count(), 10)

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


class NoteFavouriteMigrationTests(TransactionTestCase):
    def test_existing_note_migrates_to_unstarred(self):
        previous = [("notes", "0002_folder_note_folder")]
        executor = MigrationExecutor(connection)
        self.addCleanup(
            lambda: MigrationExecutor(connection).migrate(executor.loader.graph.leaf_nodes())
        )
        executor.migrate(previous)
        apps = executor.loader.project_state(previous).apps
        owner = apps.get_model("accounts", "User").objects.create(
            username="existing_owner", expires_at=timezone.now() + timedelta(days=1)
        )
        folder = apps.get_model("notes", "Folder").objects.create(owner=owner, name="Travel")
        old_notes = apps.get_model("notes", "Note").objects
        existing = old_notes.create(
            owner=owner,
            folder=folder,
            title="Before favourites",
            content=document("Existing text"),
            plain_text="Existing text",
            version=4,
        )
        MigrationExecutor(connection).migrate([("notes", "0003_note_is_favourite")])
        migrated = Note.objects.get(pk=existing.pk)
        self.assertIs(migrated.is_favourite, False)
        for field in [
            "owner_id",
            "folder_id",
            "title",
            "content",
            "plain_text",
            "version",
            "updated_at",
        ]:
            self.assertEqual(getattr(migrated, field), getattr(existing, field))
        # A v0.1.0 process can still create notes after the additive migration.
        old_writer = old_notes.create(owner=owner, title="After migration")
        self.assertIs(Note.objects.get(pk=old_writer.pk).is_favourite, False)
