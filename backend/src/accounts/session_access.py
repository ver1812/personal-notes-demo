"""Revalidate a session while holding its user's row lock for private operations."""

from django.contrib.auth import HASH_SESSION_KEY
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from .models import User


def locked_user(request):
    # Caller must hold transaction.atomic(); locking coordinates with account
    # expiry cleanup, password changes, deletion and quota admission.
    if not request.user.is_authenticated:
        return None
    user = User.objects.select_for_update().filter(pk=request.user.pk, is_active=True).first()
    if user is None or user.expires_at <= timezone.now():
        return None
    if request.session.get("absolute_expiry", 0) <= timezone.now().timestamp():
        return None
    if not constant_time_compare(
        user.get_session_auth_hash(), request.session.get(HASH_SESSION_KEY, "")
    ):
        return None
    return user
