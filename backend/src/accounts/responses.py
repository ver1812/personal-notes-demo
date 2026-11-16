from django.http import JsonResponse


def error(detail, code, status, **extra):
    return JsonResponse({"detail": detail, "code": code, **extra}, status=status)


def csrf_failure(request, reason=""):
    return error("Refresh the page and try again.", "csrf_failed", 403)


def locked_out(request, credentials=None, *args, **kwargs):
    response = error("Too many attempts. Try again later.", "rate_limited", 429)
    response["Retry-After"] = "900"
    return response
