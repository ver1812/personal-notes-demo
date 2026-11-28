import json
import secrets
from datetime import timedelta
from functools import wraps

from axes.handlers.proxy import AxesProxyHandler
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse, QueryDict
from django.middleware.csrf import get_token
from django.utils import timezone

from . import validation
from .cleanup import cleanup_expired
from .demo import seed_workspace
from .models import AdmissionPool, User
from .responses import error, locked_out
from .session_access import locked_user
from .throttles import throttle

AUTH_FAILED = "Unable to sign in with these details."


def endpoint(methods, fields=()):
    def decorate(view):
        @wraps(view)
        def wrapped(request):
            if request.method not in methods:
                response = error("Method not allowed.", "method_not_allowed", 405)
                response["Allow"] = ", ".join(methods)
                return response
            try:
                data = {}
                if request.method not in {"GET", "HEAD"}:
                    if request.content_type != "application/json":
                        return error("Send a JSON object.", "invalid_request", 400)
                    try:
                        data = json.loads(request.body)
                    except ValueError:
                        return error("Invalid JSON request.", "invalid_request", 400)
                    if not isinstance(data, dict) or set(data) - set(fields):
                        return error("Unexpected request fields.", "invalid_request", 400)
                return view(request, data)
            except (json.JSONDecodeError, UnicodeDecodeError, RequestDataTooBig, RecursionError):
                return error("Invalid or oversized JSON request.", "invalid_request", 400)
            except ValidationError as exc:
                fields_error = exc.message_dict if hasattr(exc, "message_dict") else {}
                return error(
                    "Check the supplied details.", "validation_error", 400, fields=fields_error
                )

        return wrapped

    return decorate


def session_data(request):
    if not request.user.is_authenticated:
        return {"authenticated": False}
    return {
        "authenticated": True,
        "user": {
            "username": request.user.username,
            "account_type": "guest" if request.user.is_guest else "registered",
            "expires_at": request.user.expires_at.isoformat(),
        },
        "session_expires_at": request.session.get_expiry_date().isoformat(),
    }


def start_session(request, user):
    login(request, user, backend="accounts.backends.ActiveAccountBackend")
    deadline = user.expires_at if user.is_guest else timezone.now() + timedelta(hours=12)
    request.session["absolute_expiry"] = deadline.timestamp()
    request.session.set_expiry(deadline)


@endpoint(["GET"])
def csrf(request, data):
    return JsonResponse({"csrf_token": get_token(request)})


@endpoint(["GET"])
def session(request, data):
    return JsonResponse(session_data(request))


@endpoint(["POST"], ["username", "password"])
def signup(request, data):
    if request.user.is_authenticated:
        return error("Sign out before creating another account.", "already_signed_in", 409)
    limited = throttle(request, "signup", 3, 3600)
    if limited is not None:
        return limited
    user = User(username=validation.username(data.get("username")))
    validation.password(data.get("password"), user)
    user.set_password(data["password"])
    cleanup_expired()
    try:
        with transaction.atomic():
            AdmissionPool.objects.select_for_update().get(name="registered")
            now = timezone.now()
            if User.objects.filter(is_guest=False, is_active=True, expires_at__gt=now).count() >= (
                settings.REGISTERED_ACCOUNT_LIMIT
            ):
                return error(
                    "Registered accounts are at capacity. Try again later.",
                    "registered_capacity",
                    409,
                )
            user.expires_at = now + timedelta(days=30)
            user.save(force_insert=True)
            start_session(request, user)
    except IntegrityError:
        return error("Choose another username.", "username_unavailable", 409)
    return JsonResponse(session_data(request), status=201)


@endpoint(["POST"], ["username", "password"])
def signin(request, data):
    if request.user.is_authenticated:
        return error("Sign out before signing in again.", "already_signed_in", 409)
    try:
        name, secret = validation.credentials(data)
    except ValidationError:
        return error(AUTH_FAILED, "invalid_credentials", 401)
    # Keep only the username/IP counters required for lockout, never query,
    # credential payload or arbitrary headers in Axes' persisted attempt rows.
    AxesProxyHandler.update_request(request)
    request.GET = QueryDict()
    request.POST = QueryDict()
    request.axes_user_agent = ""
    request.axes_http_accept = ""
    request.axes_path_info = "/api/auth/login/"
    # Serialize renewal with cleanup, deletion and other sign-ins for this user.
    with transaction.atomic():
        existing = User.objects.select_for_update().filter(username=name).first()
        user = authenticate(request, username=name, password=secret)
        if user is None or existing is None or user.is_guest:
            if getattr(request, "axes_locked_out", False):
                return locked_out(request)
            return error(AUTH_FAILED, "invalid_credentials", 401)
        user.expires_at = timezone.now() + timedelta(days=30)
        user.save(update_fields=["expires_at"])
        start_session(request, user)
    return JsonResponse(session_data(request))


@endpoint(["POST"])
def signout(request, data):
    logout(request)
    return JsonResponse({"authenticated": False})


@endpoint(["POST"])
def start_demo(request, data):
    if request.user.is_authenticated:
        with transaction.atomic():
            user = locked_user(request)
            if user is None:
                return error("Your session ended. Try again.", "authentication_required", 401)
            if not user.is_guest:
                return error("Sign out before starting a demo.", "already_signed_in", 409)
            return JsonResponse(session_data(request))

    limited = throttle(request, "demo", 2, 3600)
    if limited is not None:
        return limited
    cleanup_expired()
    with transaction.atomic():
        AdmissionPool.objects.select_for_update().get(name="guest")
        now = timezone.now()
        active_guests = User.objects.filter(is_guest=True, is_active=True, expires_at__gt=now)
        if active_guests.count() >= settings.GUEST_ACCOUNT_LIMIT:
            return error("Demo workspaces are at capacity. Try again later.", "guest_capacity", 409)
        user = User(
            username=f"demo_{secrets.token_hex(12)}",
            is_guest=True,
            expires_at=now + timedelta(hours=24),
        )
        user.set_unusable_password()
        user.save(force_insert=True)
        seed_workspace(user)
        start_session(request, user)
        # Keep the authenticated database session in the same commit as the workspace.
        request.session.save()
        return JsonResponse(session_data(request), status=201)


@endpoint(["POST"], ["username"])
def end_demo(request, data):
    with transaction.atomic():
        user = locked_user(request)
        if user is None:
            return error("Your demo session ended.", "authentication_required", 401)
        if not user.is_guest:
            return error("This account is not a guest workspace.", "guest_required", 403)
        if "username" in data and data["username"] != user.username:
            return error(
                "Your demo workspace changed. Reload before ending it.", "demo_changed", 409
            )
        user.delete()
        logout(request)
    return JsonResponse({"authenticated": False})


def locked_account(request, data):
    user = locked_user(request)
    if user is None or user.is_guest:
        return None, error("Sign in to continue.", "authentication_required", 401)
    if "username" in data and data["username"] != user.username:
        return None, error(
            "Your account changed. Reload your settings and try again.", "account_changed", 409
        )
    return user, None


def current_password(request, user, value):
    limited = throttle(request, "current-password", 5, 900)
    if limited is not None:
        return limited
    if not validation.is_unicode_text(value) or len(value) > 128 or not user.check_password(value):
        return error("Current password is incorrect.", "invalid_password", 400)
    return None


@endpoint(["POST"], ["current_password", "password", "username"])
def change_password(request, data):
    with transaction.atomic():
        user, failure = locked_account(request, data)
        if failure is not None:
            return failure
        failure = current_password(request, user, data.get("current_password"))
        if failure is not None:
            return failure
        validation.password(data.get("password"), user)
        user.set_password(data["password"])
        user.save(update_fields=["password"])
        # Do not update_session_auth_hash: all old sessions must fail, including this one.
        logout(request)
    return JsonResponse({"authenticated": False})


@endpoint(["DELETE"], ["current_password", "confirm", "username"])
def delete_account(request, data):
    with transaction.atomic():
        user, failure = locked_account(request, data)
        if failure is not None:
            return failure
        if data.get("confirm") is not True:
            return error("Confirm account deletion.", "confirmation_required", 400)
        failure = current_password(request, user, data.get("current_password"))
        if failure is not None:
            return failure
        user.delete()
        logout(request)
    return JsonResponse({"authenticated": False})
