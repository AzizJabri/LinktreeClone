from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .links import normalize_target, validate_target
from .models import RESERVED_SLUGS, Link, Page, fit_headline
from .themes import THEMES, contrast

BROWSER = {"HTTP_USER_AGENT": "Mozilla/5.0"}


def make_user(email="mina@example.com"):
    return get_user_model().objects.create_user(email, "correct-horse-9", first_name="Mina", last_name="B")


class TargetTests(SimpleTestCase):
    def test_accepts_what_people_type(self):
        cases = {
            "example.com": "https://example.com",
            " http://example.com/a?b=c ": "http://example.com/a?b=c",
            "example.com:8080/x": "https://example.com:8080/x",
            "me@example.com": "mailto:me@example.com",
            "+216 71 000 000": "tel:+21671000000",
            "(555) 010-9999": "tel:5550109999",
            "HTTPS://Example.com": "HTTPS://Example.com",
        }
        for typed, expected in cases.items():
            with self.subTest(typed):
                target = normalize_target(typed)
                self.assertEqual(target, expected)
                validate_target(target)

    def test_rejects_unsafe_or_broken_targets(self):
        for typed in ("javascript:alert(1)", "JavaScript:alert(1)", "data:text/html,x", "file:///etc/passwd",
                      "ftp://example.com", "mailto:nope", "tel:abc", "not a link", "https://", "http://[bad"):
            with self.subTest(typed), self.assertRaises(ValidationError):
                validate_target(normalize_target(typed))


class ThemeTests(SimpleTestCase):
    def test_every_theme_is_readable(self):
        for theme in THEMES.values():
            with self.subTest(theme.key):
                self.assertGreaterEqual(contrast(theme.paper, theme.ink), 4.5)
                self.assertGreaterEqual(contrast(theme.accent, theme.on_accent), 4.5)


class HeadlineTests(SimpleTestCase):
    def test_short_is_big_long_is_small_and_words_stay_whole(self):
        short, long = (fit_headline(t, 100, 95) for t in ("Mina", "Full-stack developer and occasional photographer"))
        self.assertGreater(short, long)
        self.assertLessEqual(12 * 0.7 * long, 100)
        for odd in ("", "x" * 80):
            self.assertGreaterEqual(fit_headline(odd, 100, 95), 7)


class PublicTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user()
        cls.page = Page.objects.create(user=cls.owner, title="Mina <b>plays</b>", slug="mina")
        cls.link = Link.objects.create(page=cls.page, name="Book", url="https://example.com/book")
        cls.hidden = Link.objects.create(page=cls.page, name="Secret gig", url="https://example.com", is_visible=False)

    def test_landing_health_and_404(self):
        self.assertContains(self.client.get("/"), "All your links on one poster")
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertContains(self.client.get("/nobody/"), "Nothing pinned here", status_code=404)

    def test_board_escapes_and_hides(self):
        response = self.client.get("/mina/")
        self.assertContains(response, "Mina &lt;b&gt;plays&lt;/b&gt;")
        self.assertContains(response, "Book")
        self.assertNotContains(response, "Secret gig")
        self.assertNotContains(response, "All boards")

    def test_views_count_once_per_visitor_and_never_the_owner_or_bots(self):
        self.client.get("/mina/", **BROWSER)
        self.client.get("/mina/", **BROWSER)
        self.client_class().get("/mina/", HTTP_USER_AGENT="Googlebot/2.1")
        self.client.force_login(self.owner)
        self.client.cookies.pop(f"pb_v{self.page.pk}")
        self.client.get("/mina/", **BROWSER)
        self.page.refresh_from_db()
        self.assertEqual(self.page.views, 1)

    def test_click_counts_and_redirects(self):
        url = reverse("link_go", args=["mina", self.link.pk])
        for _ in range(2):
            response = self.client.get(url, **BROWSER)
            self.assertRedirects(response, "https://example.com/book", fetch_redirect_response=False)
        self.link.refresh_from_db()
        self.assertEqual(self.link.clicks, 1)

    def test_phone_link_redirects(self):
        link = Link.objects.create(page=self.page, name="Call", url="tel:+21671000000")
        response = self.client.get(reverse("link_go", args=["mina", link.pk]))
        self.assertEqual((response.status_code, response["Location"]), (302, "tel:+21671000000"))

    def test_hidden_link_is_not_reachable(self):
        self.assertEqual(self.client.get(reverse("link_go", args=["mina", self.hidden.pk])).status_code, 404)

    def test_poster_has_qr_and_address(self):
        response = self.client.get("/mina/poster/")
        self.assertContains(response, "<svg")
        self.assertContains(response, "testserver/mina")
        self.assertNotContains(response, "Secret gig")


class EditorTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        self.page = Page.objects.create(user=self.user, title="Mina", slug="mina")

    def add(self, **data):
        return self.client.post(reverse("link_create", args=["mina"]), data)

    def test_login_required(self):
        self.client.logout()
        for url in (reverse("dashboard"), reverse("page_create"), reverse("page_edit", args=["mina"])):
            self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_create_board(self):
        response = self.client.post(reverse("page_create"), {"title": "Café", "slug": "My-Cafe"})
        self.assertRedirects(response, reverse("page_edit", args=["my-cafe"]))
        self.assertContains(self.client.get(reverse("dashboard")), "Café")

    def test_reserved_and_taken_addresses(self):
        for slug in ("dashboard", "Auth", "mina", "MINA"):
            with self.subTest(slug):
                response = self.client.post(reverse("page_create"), {"title": "X", "slug": slug})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors["slug"])
        self.assertEqual(Page.objects.count(), 1)

    def test_every_root_route_is_reserved(self):
        from .urls import urlpatterns

        roots = {str(p.pattern).lstrip("^").split("/")[0] for p in urlpatterns} | {"admin", "auth", "static"}
        roots = {root for root in roots if root and "<" not in root}
        self.assertLessEqual(roots, RESERVED_SLUGS)

    def test_add_edit_delete_link(self):
        self.assertEqual(self.add(name="Mail me", url="me@example.com", is_loud="on").status_code, 302)
        link = self.page.links.get()
        self.assertEqual((link.url, link.is_loud, link.is_visible), ("mailto:me@example.com", True, True))
        self.client.post(reverse("link_update", args=["mina", link.pk]), {"name": "Site", "url": "example.com"})
        link.refresh_from_db()
        self.assertEqual((link.name, link.url, link.is_loud, link.is_visible),
                         ("Site", "https://example.com", False, False))
        self.client.post(reverse("link_delete", args=["mina", link.pk]))
        self.assertFalse(self.page.links.exists())

    def test_bad_link_keeps_what_was_typed(self):
        response = self.add(name="Evil", url="javascript:alert(1)")
        self.assertContains(response, "Enter a web address", status_code=422)
        self.assertContains(response, 'value="Evil"', status_code=422)
        self.assertFalse(self.page.links.exists())

    def test_reorder(self):
        for name in "abc":
            self.add(name=name, url="example.com")
        names = lambda: "".join(self.page.links.values_list("name", flat=True))
        a = self.page.links.get(name="a")
        for direction, expected in (("up", "abc"), ("down", "bac"), ("down", "bca"), ("down", "bca"), ("up", "bac")):
            self.client.post(reverse("link_move", args=["mina", a.pk, direction]))
            self.assertEqual(names(), expected)

    def test_theme(self):
        url = reverse("page_theme", args=["mina"])
        colors = {"paper_color": "#FFFFFF", "ink_color": "#222222", "accent_color": "#00AA55"}
        self.assertEqual(self.client.post(url, {"theme": "custom", **colors}).status_code, 302)
        self.assertContains(self.client.get("/mina/"), "--accent:#00AA55")
        faint = self.client.post(url, {"theme": "custom", **colors, "ink_color": "#EEEEEE"})
        self.assertContains(faint, "hard to read", status_code=422)
        sneaky = self.client.post(url, {"theme": "custom", **colors, "ink_color": "red;x:y"})
        self.assertEqual(sneaky.status_code, 422)

    def test_failed_details_do_not_change_the_editor(self):
        Page.objects.create(user=self.user, title="Other", slug="other")
        response = self.client.post(reverse("page_details", args=["mina"]), {"title": "New", "slug": "other"})
        self.assertContains(response, "That address is taken", status_code=422)
        self.assertContains(response, reverse("link_create", args=["mina"]), status_code=422)

    def test_other_people_cannot_touch_a_board(self):
        self.add(name="a", url="example.com")
        pk = self.page.links.get().pk
        self.client.force_login(make_user("rival@example.com"))
        self.assertEqual(self.client.get(reverse("page_edit", args=["mina"])).status_code, 404)
        for name, args in (("page_details", []), ("page_theme", []), ("page_delete", []), ("link_create", []),
                           ("link_update", [pk]), ("link_delete", [pk]), ("link_move", [pk, "up"])):
            with self.subTest(name):
                self.assertEqual(self.client.post(reverse(name, args=["mina", *args])).status_code, 404)
        self.assertTrue(self.page.links.exists())

    def test_cannot_reach_a_link_through_another_board(self):
        rival = make_user("rival@example.com")
        theirs = Link.objects.create(
            page=Page.objects.create(user=rival, title="R", slug="rival"), name="x", url="https://example.com"
        )
        self.assertEqual(self.client.post(reverse("link_delete", args=["mina", theirs.pk])).status_code, 404)

    def test_delete_needs_post(self):
        url = reverse("page_delete", args=["mina"])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertFalse(Page.objects.exists())
