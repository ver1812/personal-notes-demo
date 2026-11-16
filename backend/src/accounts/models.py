from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    username = models.CharField(
        max_length=30,
        unique=True,
        validators=[
            RegexValidator(r"^[a-z0-9_]{3,30}$", "Use 3–30 lowercase letters, digits or _. ")
        ],
    )
    is_guest = models.BooleanField(default=False)
    expires_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(Lower("username"), name="user_username_ci_unique")]

    def save(self, *args, **kwargs):
        self.username = self.username.lower()
        super().save(*args, **kwargs)


class AdmissionPool(models.Model):
    name = models.CharField(max_length=16, primary_key=True)


class ThrottleCache(models.Model):
    """Schema for Django's database cache; values are managed by its backend."""

    cache_key = models.CharField(max_length=255, primary_key=True)
    value = models.TextField()
    expires = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "account_throttle_cache"
