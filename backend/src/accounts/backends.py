from django.contrib.auth.backends import ModelBackend
from django.utils import timezone


class ActiveAccountBackend(ModelBackend):
    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and user.expires_at > timezone.now()
