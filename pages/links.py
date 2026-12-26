"""Turning what people actually type into safe link targets."""
import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email

ALLOWED_SCHEMES = ("http", "https", "mailto", "tel")
_PHONE = re.compile(r"\+?[\d\s().-]{6,24}")
_web_url = URLValidator(schemes=["http", "https"])


def _is_email(value):
    try:
        validate_email(value)
    except ValidationError:
        return False
    return True


def normalize_target(value):
    """'example.com' -> https, 'me@example.com' -> mailto, '+216 71 000 000' -> tel."""
    value = value.strip()
    if _is_email(value):
        return f"mailto:{value}"
    if _PHONE.fullmatch(value) and sum(c.isdigit() for c in value) >= 6 and not re.fullmatch(
        r"\d{1,3}(\.\d{1,3}){3}", value
    ):
        return "tel:" + re.sub(r"[^\d+]", "", value)
    if value and not re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", value, re.IGNORECASE):
        return f"https://{value}"
    return value


def validate_target(value):
    error = ValidationError(
        "Enter a web address, an email address or a phone number.", code="invalid_target"
    )
    try:
        parts = urlsplit(value)
    except ValueError:
        raise error
    if parts.scheme in ("http", "https"):
        try:
            _web_url(value)
        except ValidationError:
            raise error
    elif parts.scheme == "mailto":
        if not _is_email(parts.path):
            raise error
    elif parts.scheme == "tel":
        if not re.fullmatch(r"\+?\d{6,20}", parts.path):
            raise error
    else:
        raise error


def display_target(value):
    """Short human form of a target, used on the poster and in the editor."""
    parts = urlsplit(value)
    if parts.scheme in ("mailto", "tel"):
        return parts.path
    return (parts.netloc.removeprefix("www.") + parts.path).rstrip("/")
