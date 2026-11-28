from accounts import views as accounts
from core.views import health
from django.conf import settings
from django.http import FileResponse, HttpResponseNotFound, JsonResponse
from django.urls import path, re_path
from django.views.decorators.csrf import csrf_exempt
from notes import views as notes


# Unmatched routes cannot mutate data; return the same JSON 404 for every method.
@csrf_exempt
def api_not_found(request, **kwargs):
    return JsonResponse({"detail": "Not found."}, status=404)


def missing_asset(request, **kwargs):
    return HttpResponseNotFound("Asset not found", content_type="text/plain")


def spa(request, **kwargs):
    return FileResponse((settings.SPA_ROOT / "index.html").open("rb"), content_type="text/html")


urlpatterns = [
    path("api/health/", health),
    path("api/auth/csrf/", accounts.csrf),
    path("api/auth/session/", accounts.session),
    path("api/auth/signup/", accounts.signup),
    path("api/auth/login/", accounts.signin),
    path("api/auth/logout/", accounts.signout),
    path("api/auth/demo/", accounts.start_demo),
    path("api/auth/demo/end/", accounts.end_demo),
    path("api/auth/change-password/", accounts.change_password),
    path("api/auth/account/", accounts.delete_account),
    path("api/notes/", notes.collection),
    path("api/notes/<uuid:note_id>/", notes.detail),
    path("api/notes/<uuid:note_id>/trash/", notes.lifecycle, {"trash": True}),
    path("api/notes/<uuid:note_id>/restore/", notes.lifecycle, {"trash": False}),
    path("api/folders/", notes.folders),
    path("api/folders/<uuid:folder_id>/", notes.folder_detail),
    re_path(r"^api(?:/.*)?$", api_not_found),
    re_path(r"^(?:assets|static)(?:/.*)?$", missing_asset),
    path("", spa),
    re_path(r"^(?:signup|signin)/?$", spa),
    re_path(r"^workspace(?:/(?:notes|favourites|folders|trash|settings))?/?$", spa),
    re_path(r"^workspace/notes/[0-9a-fA-F-]{36}/?$", spa),
]
