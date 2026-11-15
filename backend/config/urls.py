from core.views import health
from django.http import FileResponse, HttpResponseNotFound, JsonResponse
from django.urls import path, re_path

from . import settings


def api_not_found(request, **kwargs):
    return JsonResponse({"detail": "Not found."}, status=404)


def missing_asset(request, **kwargs):
    return HttpResponseNotFound("Asset not found", content_type="text/plain")


def spa(request, **kwargs):
    return FileResponse((settings.SPA_ROOT / "index.html").open("rb"), content_type="text/html")


urlpatterns = [
    path("api/health/", health),
    re_path(r"^api(?:/.*)?$", api_not_found),
    re_path(r"^(?:assets|static)(?:/.*)?$", missing_asset),
    path("", spa),
    re_path(r"^workspace(?:/(?:notes|folders|trash|settings))?/?$", spa),
    re_path(r"^workspace/notes/[0-9a-fA-F-]{36}/?$", spa),
]
