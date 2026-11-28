import json
from functools import wraps
from uuid import UUID

from accounts.responses import error
from accounts.session_access import locked_user
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.db import transaction
from django.db.models import F, Q, Value
from django.db.models.functions import Lower, Substr
from django.http import HttpResponse, JsonResponse
from django.utils import timezone

from .content import validate_content
from .models import Folder, Note

MAX_REQUEST_BYTES = 128 * 1024
NOTE_LIMIT = 25
FOLDER_LIMIT = 10


def api(methods):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                response = error("Method not allowed.", "method_not_allowed", 405)
                response["Allow"] = ", ".join(methods)
                return response
            try:
                with transaction.atomic():
                    owner = locked_user(request)
                    if owner is None:
                        return error("Sign in to continue.", "authentication_required", 401)
                    return view(request, owner, *args, **kwargs)
            except (json.JSONDecodeError, UnicodeDecodeError, RequestDataTooBig, RecursionError):
                return error("Invalid or oversized JSON request.", "invalid_request", 400)
            except ValidationError as exc:
                fields = exc.message_dict if hasattr(exc, "message_dict") else {}
                return error("Check the supplied details.", "validation_error", 400, fields=fields)

        return wrapped

    return decorate


def body(request, allowed):
    if request.content_type != "application/json":
        raise ValidationError({"request": "Send a JSON object."})
    raw = request.body
    if len(raw) > MAX_REQUEST_BYTES:
        raise RequestDataTooBig
    try:
        value = json.loads(raw)
    except ValueError:
        raise ValidationError({"request": "Invalid JSON request."}) from None
    if not isinstance(value, dict) or set(value) - allowed:
        raise ValidationError({"request": "Unexpected request fields."})
    return value


def folder_not_found():
    return error("Folder not found.", "not_found", 404)


def folder_uuid(value):
    if isinstance(value, str):
        try:
            return UUID(value)
        except ValueError:
            pass
    raise ValidationError({"folder": "Use a folder ID or choose No folder."})


def note_data(request, owner):
    allowed = {"title", "content", "folder"}
    if request.method == "PATCH":
        allowed.add("is_favourite")
    value = body(request, allowed)
    if "is_favourite" in value and not isinstance(value["is_favourite"], bool):
        raise ValidationError({"is_favourite": "Use true or false."})
    if "folder" in value:
        folder = value.pop("folder")
        value["folder_id"] = None if folder is None else folder_uuid(folder)
        if (
            folder is not None
            and not Folder.objects.filter(owner=owner, pk=value["folder_id"]).exists()
        ):
            return None
    if "title" in value:
        title = value["title"]
        if not isinstance(title, str) or len(title) > 200 or "\x00" in title:
            raise ValidationError({"title": "Use a title of at most 200 characters."})
        try:
            title.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValidationError({"title": "Use valid Unicode text."}) from exc
    if "content" in value:
        value["content"], value["plain_text"] = validate_content(value["content"])
    return value


def serialize(note, full=False):
    result = {
        "id": str(note.pk),
        "title": note.title or "Untitled note",
        "folder": str(note.folder_id) if note.folder_id else None,
        "is_favourite": note.is_favourite,
        "version": note.version,
        "created_at": note.created_at.isoformat(),
        "updated_at": note.updated_at.isoformat(),
        "trashed_at": note.trashed_at.isoformat() if note.trashed_at else None,
    }
    if full:
        result["content"] = note.content
    else:
        result["preview"] = note.list_preview
    return result


def etag(note):
    return f'"{note.pk}:{note.version}"'


def note_response(note, status=200):
    response = JsonResponse(serialize(note, full=True), status=status)
    response["ETag"] = etag(note)
    return response


def validate_query(request, allowed):
    if set(request.GET) - allowed or any(len(v) != 1 for _, v in request.GET.lists()):
        raise ValidationError({"query": "Unexpected or repeated query parameters."})


@api(["GET", "POST"])
def collection(request, owner):
    if request.method == "POST":
        validate_query(request, set())
        data = note_data(request, owner)
        if data is None:
            return folder_not_found()
        # api() holds the owner's row lock through both count and insert.
        if Note.objects.filter(owner=owner).count() >= NOTE_LIMIT:
            return error(
                "Note limit reached. Permanently delete a note from Trash.", "note_quota", 409
            )
        return note_response(Note.objects.create(owner=owner, **data), 201)
    validate_query(request, {"q", "view", "folder"})
    query = request.GET.get("q", "")
    view = request.GET.get("view", "active")
    if len(query) > 200 or "\x00" in query:
        raise ValidationError({"q": "Use at most 200 search characters."})
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValidationError({"q": "Use valid Unicode text."}) from exc
    if view not in {"active", "favourites", "trash"}:
        raise ValidationError({"view": "Choose active, favourites or trash."})
    notes = Note.objects.filter(owner=owner, trashed_at__isnull=view != "trash")
    if view == "favourites":
        notes = notes.filter(is_favourite=True)
    folder = request.GET.get("folder")
    if folder == "none":
        notes = notes.filter(folder__isnull=True)
    elif folder is not None:
        folder_id = folder_uuid(folder)
        if not Folder.objects.filter(owner=owner, pk=folder_id).exists():
            return folder_not_found()
        notes = notes.filter(folder_id=folder_id)
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(plain_text__icontains=query))
    notes = notes.annotate(list_preview=Substr("plain_text", 1, 160)).defer(
        "content", "plain_text"
    )[:NOTE_LIMIT]
    return JsonResponse({"notes": [serialize(note) for note in notes]})


def precondition(request, note):
    expected = request.headers.get("If-Match")
    if expected is None:
        return error("Supply the note's ETag in If-Match.", "precondition_required", 428)
    if expected != etag(note):
        return error("This note has changed. Reload its saved version.", "precondition_failed", 412)


def update_note(note, data):
    for field, value in data.items():
        setattr(note, field, value)
    note.version += 1
    note.save(update_fields=[*data, "version", "updated_at"])
    return note_response(note)


@api(["GET", "PATCH", "DELETE"])
def detail(request, owner, note_id):
    notes = Note.objects.filter(owner=owner, pk=note_id)
    if request.method != "GET":
        notes = notes.select_for_update()
    note = notes.first()
    if note is None:
        return error("Note not found.", "not_found", 404)
    validate_query(request, set())
    if request.method == "GET":
        return note_response(note)
    if (failure := precondition(request, note)) is not None:
        return failure
    if request.method == "DELETE":
        if note.trashed_at is None:
            return error("Move this note to Trash first.", "note_active", 409)
        note.delete()
        return HttpResponse(status=204)
    if note.trashed_at is not None:
        return error("Restore this note before editing it.", "note_trashed", 409)
    data = note_data(request, owner)
    if data is None:
        return folder_not_found()
    return update_note(note, data)


@api(["POST"])
def lifecycle(request, owner, note_id, trash):
    note = Note.objects.select_for_update().filter(owner=owner, pk=note_id).first()
    if note is None:
        return error("Note not found.", "not_found", 404)
    validate_query(request, set())
    if (failure := precondition(request, note)) is not None:
        return failure
    if request.body:
        body(request, set())
    if trash and note.trashed_at is not None:
        return error("This note is already in Trash.", "note_trashed", 409)
    if not trash and note.trashed_at is None:
        return error("This note is already active.", "note_active", 409)
    return update_note(note, {"trashed_at": timezone.now() if trash else None})


def folder_name(request):
    name = body(request, {"name"}).get("name")
    if isinstance(name, str):
        name = name.strip()
        if 1 <= len(name) <= 60 and "\x00" not in name:
            try:
                name.encode("utf-8")
                return name
            except UnicodeEncodeError:
                pass
    raise ValidationError({"name": "Use a folder name of 1–60 characters."})


def serialize_folder(folder):
    return {"id": str(folder.pk), "name": folder.name}


def name_taken(folders, name):
    return folders.alias(lower_name=Lower("name")).filter(lower_name=Lower(Value(name))).exists()


def duplicate_folder():
    return error("A folder with that name already exists.", "folder_name_taken", 409)


@api(["GET", "POST"])
def folders(request, owner):
    validate_query(request, set())
    owned = Folder.objects.filter(owner=owner)
    if request.method == "GET":
        return JsonResponse({"folders": [serialize_folder(folder) for folder in owned]})
    name = folder_name(request)
    if name_taken(owned, name):
        return duplicate_folder()
    if owned.count() >= FOLDER_LIMIT:
        return error("Folder limit reached. Delete a folder first.", "folder_quota", 409)
    return JsonResponse(serialize_folder(Folder.objects.create(owner=owner, name=name)), status=201)


@api(["PATCH", "DELETE"])
def folder_detail(request, owner, folder_id):
    owned = Folder.objects.filter(owner=owner)
    folder = owned.filter(pk=folder_id).first()
    if folder is None:
        return folder_not_found()
    validate_query(request, set())
    if request.method == "DELETE":
        # api() holds the same owner lock as note mutations through unfiling and deletion.
        Note.objects.filter(owner=owner, folder=folder).update(
            folder=None, version=F("version") + 1, updated_at=timezone.now()
        )
        folder.delete()
        return HttpResponse(status=204)
    name = folder_name(request)
    if name_taken(owned.exclude(pk=folder_id), name):
        return duplicate_folder()
    folder.name = name
    folder.save(update_fields=["name"])
    return JsonResponse(serialize_folder(folder))
