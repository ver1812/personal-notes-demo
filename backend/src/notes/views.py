import json
from functools import wraps

from accounts.responses import error
from accounts.session_access import locked_user
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Substr
from django.http import JsonResponse

from .content import validate_content
from .models import Note

MAX_REQUEST_BYTES = 128 * 1024
NOTE_LIMIT = 25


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


def body(request):
    if request.content_type != "application/json":
        raise ValidationError({"request": "Send a JSON object."})
    raw = request.body
    if len(raw) > MAX_REQUEST_BYTES:
        raise RequestDataTooBig
    try:
        value = json.loads(raw)
    except ValueError:
        raise ValidationError({"request": "Invalid JSON request."}) from None
    if not isinstance(value, dict) or set(value) - {"title", "content", "folder"}:
        raise ValidationError({"request": "Unexpected request fields."})
    if "folder" in value and value["folder"] is not None:
        raise ValidationError({"folder": "Folders are not available yet. Use null."})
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
        "folder": None,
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
        data = body(request)
        # api() holds the owner's row lock through both count and insert.
        if Note.objects.filter(owner=owner).count() >= NOTE_LIMIT:
            return error(
                "Note limit reached. Permanently delete a note from Trash.", "note_quota", 409
            )
        return note_response(Note.objects.create(owner=owner, **data_without_folder(data)), 201)
    validate_query(request, {"q", "view"})
    query = request.GET.get("q", "")
    view = request.GET.get("view", "active")
    if len(query) > 200 or "\x00" in query:
        raise ValidationError({"q": "Use at most 200 search characters."})
    try:
        query.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValidationError({"q": "Use valid Unicode text."}) from exc
    if view not in {"active", "trash"}:
        raise ValidationError({"view": "Choose active or trash."})
    notes = Note.objects.filter(owner=owner, trashed_at__isnull=view == "active")
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(plain_text__icontains=query))
    notes = notes.annotate(list_preview=Substr("plain_text", 1, 160)).defer(
        "content", "plain_text"
    )[:NOTE_LIMIT]
    return JsonResponse({"notes": [serialize(note) for note in notes]})


def data_without_folder(data):
    return {key: value for key, value in data.items() if key != "folder"}


@api(["GET", "PATCH"])
def detail(request, owner, note_id):
    notes = Note.objects.filter(owner=owner, pk=note_id)
    if request.method == "PATCH":
        notes = notes.select_for_update()
    note = notes.first()
    if note is None:
        return error("Note not found.", "not_found", 404)
    validate_query(request, set())
    if request.method == "GET":
        return note_response(note)
    expected = request.headers.get("If-Match")
    if expected is None:
        return error("Supply the note's ETag in If-Match.", "precondition_required", 428)
    if expected != etag(note):
        return error("This note has changed. Reload its saved version.", "precondition_failed", 412)
    if note.trashed_at is not None:
        return error("Restore this note before editing it.", "note_trashed", 409)
    data = data_without_folder(body(request))
    for field, value in data.items():
        setattr(note, field, value)
    note.version += 1
    note.save(update_fields=[*data, "version", "updated_at"])
    return note_response(note)
