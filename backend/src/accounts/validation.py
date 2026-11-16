import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


class MaximumLengthValidator:
    def validate(self, password, _user=None):
        if len(password) > 128:
            raise ValidationError(self.get_help_text())

    def get_help_text(self):
        return "Use at most 128 characters."


def username(value):
    if not isinstance(value, str) or not re.fullmatch(r"\w{3,30}", value, flags=re.ASCII):
        raise ValidationError({"username": ["Use 3–30 ASCII letters, digits or underscores."]})
    value = value.lower()
    if value.startswith("demo_"):
        raise ValidationError({"username": ["This prefix is reserved."]})
    return value


def is_unicode_text(value):
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def password(value, user):
    if not is_unicode_text(value):
        raise ValidationError({"password": ["Enter a valid Unicode password."]})
    try:
        validate_password(value, user)
    except ValidationError as error:
        raise ValidationError({"password": error.messages}) from None


def credentials(data):
    name = username(data.get("username"))
    secret = data.get("password")
    if not is_unicode_text(secret) or not 15 <= len(secret) <= 128:
        raise ValidationError("Unable to sign in with these details.")
    return name, secret
