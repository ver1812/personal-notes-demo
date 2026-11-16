from django.contrib.auth import logout
from django.utils import timezone


class AccountExpiryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            deadline = request.session.get("absolute_expiry", 0)
            if request.user.expires_at <= timezone.now() or deadline <= timezone.now().timestamp():
                logout(request)
        return self.get_response(request)
