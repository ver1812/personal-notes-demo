from core.views import health
from django.conf import settings
from django.http import FileResponse, HttpResponseNotFound, JsonResponse
from django.urls import path, re_path
from django.views.decorators.csrf import csrf_exempt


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
    re_path(r"^api(?:/.*)?$", api_not_found),
    re_path(r"^(?:assets|static)(?:/.*)?$", missing_asset),
    path("", spa),
    re_path(r"^workspace(?:/(?:notes|folders|trash|settings))?/?$", spa),
    re_path(r"^workspace/notes/[0-9a-fA-F-]{36}/?$", spa),
]
