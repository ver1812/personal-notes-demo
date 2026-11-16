from axes.models import AccessAttempt
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone

from .models import ThrottleCache, User

BATCH_SIZE = 100


def cleanup_expired():
    """One bounded, idempotent batch. Recheck expiry while holding each user lock."""
    now = timezone.now()
    with transaction.atomic():
        ids = list(
            User.objects.select_for_update(skip_locked=True)
            .filter(expires_at__lte=now)
            .order_by("pk")
            .values_list("pk", flat=True)[:BATCH_SIZE]
        )
        deleted, _ = User.objects.filter(pk__in=ids, expires_at__lte=now).delete()
    for model, field in [(Session, "expire_date"), (ThrottleCache, "expires")]:
        keys = list(
            model.objects.filter(**{f"{field}__lte": now})
            .order_by("pk")
            .values_list("pk", flat=True)[:BATCH_SIZE]
        )
        model.objects.filter(pk__in=keys, **{f"{field}__lte": now}).delete()
    cutoff = now - timezone.timedelta(minutes=15)
    attempts = list(
        AccessAttempt.objects.filter(attempt_time__lt=cutoff)
        .order_by("pk")
        .values_list("pk", flat=True)[:BATCH_SIZE]
    )
    AccessAttempt.objects.filter(pk__in=attempts, attempt_time__lt=cutoff).delete()
    return deleted
