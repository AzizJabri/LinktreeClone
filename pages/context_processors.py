from django.conf import settings


def site(request):
    return {"email_enabled": settings.EMAIL_ENABLED}
