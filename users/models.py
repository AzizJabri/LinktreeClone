import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils.crypto import get_random_string
from django.utils.text import slugify

from .custom_fields import CountryField
from .managers import CustomUserManager


class User(AbstractUser):
    username = None
    email = models.EmailField(
        "email address",
        unique=True,
        error_messages={"unique": "There is already an account with this email."},
    )
    first_name = models.CharField(max_length=30)
    last_name = models.CharField(max_length=30)
    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = CustomUserManager()

    def __str__(self):
        return self.email


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    username = models.SlugField(
        max_length=255, unique=True, error_messages={"unique": "That username is taken."}
    )
    bio = models.TextField(max_length=500, blank=True)
    location = CountryField(max_length=30, blank=True)

    def __str__(self):
        return self.username

    @property
    def place(self):
        return "" if self.location in ("", "NONE") else self.get_location_display()

    @property
    def avatar_url(self):
        """URL of the photo, or '' when there isn't one. The version busts browser caches."""
        try:
            version = int(self.photo.updated_at.timestamp())
        except Photo.DoesNotExist:
            return ""
        return f"{reverse('avatar', args=[self.pk])}?v={version}"


class Photo(models.Model):
    """Profile photo, kept in Postgres: small (~20 KB WebP) and it survives redeploys,
    which files on a free host's disk do not. Separate table so it's never loaded by accident."""

    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name="photo")
    data = models.BinaryField()
    updated_at = models.DateTimeField(auto_now=True)


class Attempt(models.Model):
    """A counter used by limits.py."""

    key = models.CharField(max_length=100, unique=True)
    count = models.PositiveIntegerField(default=1)
    expires_at = models.DateTimeField(db_index=True)


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, raw=False, **kwargs):
    """Every account gets a profile, including ones made by createsuperuser or the admin."""
    if created and not raw:
        base = slugify(f"{instance.first_name} {instance.last_name}") or "someone"
        Profile.objects.create(user=instance, username=f"{base}-{get_random_string(6).lower()}")
