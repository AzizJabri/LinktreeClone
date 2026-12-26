import io
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Attempt

User = get_user_model()
PASSWORD = "correct-horse-9"


def make_user(email="mina@example.com", **extra):
    return User.objects.create_user(email, PASSWORD, **{"first_name": "Mina", "last_name": "B", **extra})


def photo(size=(900, 600), kind="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", size, "red").save(buffer, kind)
    return SimpleUploadedFile("me.png", buffer.getvalue())


class AccountTests(TestCase):
    def register(self, **extra):
        data = {"first_name": "Al", "last_name": "B", "email": "Al@Example.com", "password1": PASSWORD,
                "password2": PASSWORD, **extra}
        return self.client.post(reverse("register"), data)

    def test_register_logs_in_and_makes_a_profile(self):
        self.assertRedirects(self.register(), reverse("page_create"))
        user = User.objects.get()
        self.assertEqual(user.email, "al@example.com")
        self.assertTrue(user.profile.username.startswith("al-b-"))

    def test_same_name_twice_and_same_email_twice(self):
        self.register()
        self.client.logout()
        self.assertEqual(self.register(email="other@example.com").status_code, 302)
        self.client.logout()
        self.assertContains(self.register(email="AL@example.com"), "already an account")

    def test_names_without_latin_letters(self):
        self.assertTrue(make_user(first_name="مينا", last_name="ب").profile.username.startswith("someone-"))

    def test_superuser_gets_a_profile(self):
        user = User.objects.create_superuser("root@example.com", PASSWORD, first_name="R", last_name="T")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
        self.assertEqual(self.client.get("/admin/users/user/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/users/user/{user.pk}/change/").status_code, 200)
        self.assertEqual(self.client.get("/admin/pages/page/add/").status_code, 200)

    def test_login(self):
        make_user()
        wrong = self.client.post(reverse("login"), {"username": "mina@example.com", "password": "x"})
        unknown = self.client.post(reverse("login"), {"username": "who@example.com", "password": "x"})
        for response in (wrong, unknown):  # same message, so accounts can't be probed
            self.assertContains(response, "don&#x27;t match an account")
        data = {"username": "MINA@example.com", "password": PASSWORD}
        self.assertRedirects(self.client.post(reverse("login"), data), reverse("dashboard"))

    def test_login_ignores_offsite_next(self):
        make_user()
        data = {"username": "mina@example.com", "password": PASSWORD, "next": "https://evil.example"}
        self.assertRedirects(self.client.post(reverse("login"), data), reverse("dashboard"))

    def test_logout_needs_post(self):
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), "/")

    def test_change_password(self):
        self.client.force_login(make_user())
        data = {"old_password": PASSWORD, "new_password1": "battery-staple-7", "new_password2": "battery-staple-7"}
        self.assertRedirects(self.client.post(reverse("password_change"), data), reverse("profile"))

    @override_settings(EMAIL_ENABLED=True)
    def test_password_reset_round_trip(self):
        make_user()
        self.client.post(reverse("password_reset"), {"email": "mina@example.com"})
        link = re.search(r"http://testserver(\S+)", mail.outbox[0].body).group(1)
        form_url = self.client.get(link, follow=True).request["PATH_INFO"]
        data = {"new_password1": "battery-staple-7", "new_password2": "battery-staple-7"}
        self.assertRedirects(self.client.post(form_url, data), reverse("dashboard"))
        self.assertContains(self.client.get(link), "That link has expired")

    @override_settings(EMAIL_ENABLED=False)
    def test_password_reset_is_honest_without_email(self):
        make_user()
        response = self.client.post(reverse("password_reset"), {"email": "mina@example.com"})
        self.assertContains(response, "can't send email yet")
        self.assertEqual(mail.outbox, [])


class LimitTests(TestCase):
    def login(self, password="wrong", email="mina@example.com", url="login", **extra):
        return self.client.post(reverse(url), {"username": email, "password": password}, **extra)

    def test_guessing_is_stopped_then_allowed_again(self):
        make_user()
        for _ in range(10):
            self.assertContains(self.login(), "match an account")
        self.assertContains(self.login(PASSWORD), "Too many tries")
        self.assertRedirects(self.login(PASSWORD, REMOTE_ADDR="10.0.0.9"), reverse("dashboard"))
        self.client.logout()
        Attempt.objects.update(expires_at=timezone.now())
        self.assertRedirects(self.login(PASSWORD), reverse("dashboard"))

    def test_a_right_password_resets_the_count(self):
        make_user()
        for _ in range(2):
            for _ in range(9):
                self.login()
            self.assertRedirects(self.login(PASSWORD), reverse("dashboard"))
            self.client.logout()

    def test_many_accounts_from_one_network(self):
        make_user()
        for n in range(50):
            self.login(email=f"a{n}@example.com")
        self.assertContains(self.login(PASSWORD), "Too many tries")

    def test_admin_login_is_limited_too(self):
        User.objects.create_superuser("root@example.com", PASSWORD, first_name="R", last_name="T")
        for _ in range(10):
            self.login(email="root@example.com", url="admin:login")
        self.assertContains(self.login(PASSWORD, "root@example.com", "admin:login"), "Too many tries")

    @override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
    def test_visitor_address_behind_the_proxy(self):
        make_user()
        for _ in range(10):
            self.login(headers={"CF-Connecting-IP": "203.0.113.5"})
        self.assertContains(self.login(PASSWORD, headers={"CF-Connecting-IP": "203.0.113.5"}), "Too many tries")
        self.assertRedirects(
            self.login(PASSWORD, headers={"CF-Connecting-IP": "203.0.113.6"}), reverse("dashboard")
        )

    @override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
    def test_unknown_address_never_locks_everyone_out(self):
        make_user()
        for n in range(60):
            self.login(email=f"a{n}@example.com")
        self.assertRedirects(self.login(PASSWORD), reverse("dashboard"))

    def test_bulk_sign_ups(self):
        for n in range(21):
            data = {"first_name": "Al", "last_name": "B", "email": f"a{n}@example.com",
                    "password1": PASSWORD, "password2": PASSWORD}
            response = self.client.post(reverse("register"), data)
            self.client.logout()
        self.assertContains(response, "Too many new accounts")
        self.assertEqual(User.objects.count(), 20)

    def reset(self, email, **extra):
        return self.client.post(reverse("password_reset"), {"email": email}, **extra)

    @override_settings(EMAIL_ENABLED=True)
    def test_reset_limits_do_not_reveal_accounts(self):
        make_user()
        for email in ("mina@example.com", "nobody@example.com"):
            for _ in range(3):
                self.assertRedirects(self.reset(email), reverse("password_reset_done"))
            self.assertContains(self.reset(email), "Too many requests")
        self.assertEqual(len(mail.outbox), 3)

    @override_settings(EMAIL_ENABLED=True)
    def test_daily_email_cap(self):
        for n in range(41):
            make_user(f"a{n}@example.com")
            response = self.reset(f"a{n}@example.com", REMOTE_ADDR=f"10.0.0.{n}")
        self.assertContains(response, "more emails today")
        self.assertEqual(len(mail.outbox), 40)

    def test_nothing_personal_is_stored(self):
        self.login()
        self.assertFalse(Attempt.objects.filter(key__contains="mina").exists())
        self.assertFalse(Attempt.objects.filter(key__contains="127.0").exists())


class ProfileTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def save(self, **extra):
        return self.client.post(reverse("profile"), {"username": "mina", "bio": "", "location": "", **extra})

    def test_photo_is_resized_served_and_removable(self):
        self.assertRedirects(self.save(avatar=photo(), location="TN"), reverse("profile"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.place, "Tunisia")
        response = self.client.get(self.user.profile.avatar_url)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (400, 400))
        self.save(remove_avatar="on")
        self.assertEqual(User.objects.get().profile.avatar_url, "")

    def test_non_images_are_refused(self):
        for content in (b"<svg onload=alert(1)>", b"\x89PNG\r\n\x1a\nbroken"):
            response = self.save(avatar=SimpleUploadedFile("x.png", content))
            self.assertContains(response, "isn&#x27;t a photo")

    def test_taken_username(self):
        make_user("other@example.com").profile.__class__.objects.exclude(user=self.user).update(username="taken")
        self.assertContains(self.save(username="taken"), "That username is taken")
