"""Limits on guessing passwords, bulk sign-ups and using the reset form to send junk mail.

Counted in the database because the site runs several processes that share nothing else.
Keys are hashed, so no addresses are stored, and rows are deleted once they expire.
"""

import ipaddress
from datetime import timedelta

from django.conf import settings
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Attempt

MINUTE, HOUR, DAY = timedelta(minutes=1), timedelta(hours=1), timedelta(days=1)

LIMITS = {
    # Failed logins: one person on one account, one network, and one account from everywhere.
    "login": (10, 15 * MINUTE),
    "login-ip": (50, 15 * MINUTE),
    "login-email": (100, 15 * MINUTE),
    "register-ip": (20, HOUR),
    "reset-email": (3, HOUR),
    "reset-ip": (10, HOUR),
    # Emails sent by the whole site. The mail plan allows 100 a day, shared with other apps.
    "reset-all": (40, DAY),
}


def client_ip(request):
    """The visitor's address, or '' if unknown, in which case address limits are skipped.
    Behind a proxy REMOTE_ADDR is the proxy, and limiting that would lock everybody out."""
    header = settings.CLIENT_IP_HEADER
    raw = request.headers.get(header, "") if header else request.META.get("REMOTE_ADDR", "")
    try:
        ip = ipaddress.ip_address(raw.strip())
    except ValueError:
        return ""
    if ip.version == 6:  # one household usually has a whole /64
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


def _key(name, parts):
    return f"{name}:{salted_hmac('users.limits', repr(parts), algorithm='sha256').hexdigest()}"


def blocked(name, *parts):
    return Attempt.objects.filter(
        key=_key(name, parts), expires_at__gt=timezone.now(), count__gte=LIMITS[name][0]
    ).exists()


def hit(name, *parts):
    now = timezone.now()
    Attempt.objects.filter(expires_at__lte=now).delete()
    row, created = Attempt.objects.get_or_create(
        key=_key(name, parts), defaults={"expires_at": now + LIMITS[name][1]}
    )
    if not created:
        Attempt.objects.filter(pk=row.pk).update(count=F("count") + 1)


def clear(name, *parts):
    Attempt.objects.filter(key=_key(name, parts)).delete()
