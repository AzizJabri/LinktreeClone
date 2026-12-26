from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Max
from django.urls import reverse

from .links import display_target, validate_target
from .themes import CUSTOM, DEFAULT_THEME, THEME_CHOICES, THEMES, Theme

# Boards live at the site root, so these can never be board addresses.
RESERVED_SLUGS = {
    "admin", "auth", "dashboard", "static", "media", "avatar", "healthz", "api", "about",
    "login", "logout", "register", "signup", "help", "support", "terms", "privacy",
    "index", "new", "page", "link", "robots", "favicon", "pinboard",
}

hex_color = RegexValidator(r"^#[0-9A-Fa-f]{6}\Z", "Use a colour like #F4461F.")


def validate_not_reserved(value):
    if value.lower() in RESERVED_SLUGS:
        raise ValidationError("That address is reserved. Try another one.", code="reserved")


def fit_headline(text, width, height, largest=25, smallest=7):
    """Biggest type size at which a headline fills a width x height box without breaking a word.

    Everything is in the same relative unit (cqw in the CSS). The display face averages
    about 0.7em per character, so a greedy line-wrap estimate is close enough.
    """
    words = [len(word) for word in text.split()] or [1]
    size = largest
    while size > smallest:
        per_line = width / (0.7 * size)
        lines, used = 1, 0
        for word in words:
            if used and used + 1 + word > per_line:
                lines, used = lines + 1, word
            else:
                used += word + (1 if used else 0)
        if max(words) <= per_line and lines * size * 0.92 <= height:
            break
        size -= 0.5
    return size


class Page(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=80)
    tagline = models.CharField(max_length=160, blank=True)
    slug = models.SlugField(
        max_length=60,
        unique=True,
        validators=[validate_not_reserved],
        error_messages={"unique": "That address is taken. Try another one."},
    )
    theme = models.CharField(max_length=20, choices=THEME_CHOICES, default=DEFAULT_THEME)
    paper_color = models.CharField(max_length=7, default="#F5EAD6", validators=[hex_color])
    ink_color = models.CharField(max_length=7, default="#21130F", validators=[hex_color])
    accent_color = models.CharField(max_length=7, default="#F4461F", validators=[hex_color])
    views = models.PositiveIntegerField(default=0, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.slug

    def get_absolute_url(self):
        return reverse("page_detail", args=[self.slug])

    @property
    def headline_size(self):
        return fit_headline(self.title, width=100, height=95)

    @property
    def print_size(self):
        return fit_headline(self.title, width=86, height=56)

    @property
    def colors(self):
        if self.theme == CUSTOM:
            return Theme(CUSTOM, "Custom", self.paper_color, self.ink_color, self.accent_color)
        return THEMES.get(self.theme, THEMES[DEFAULT_THEME])


class Link(models.Model):
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="links")
    name = models.CharField(max_length=80)
    url = models.CharField(max_length=500, validators=[validate_target])
    position = models.PositiveIntegerField(default=0, editable=False)
    is_visible = models.BooleanField(default=True)
    is_loud = models.BooleanField(default=False)
    clicks = models.PositiveIntegerField(default=0, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self._state.adding and not self.position:
            last = self.page.links.aggregate(last=Max("position"))["last"]
            self.position = (last or 0) + 1
        super().save(*args, **kwargs)

    @property
    def display_url(self):
        return display_target(self.url)

    def move(self, direction):
        """Swap places with a neighbour; renumbers so gaps and ties can't build up."""
        links = list(self.page.links.all())
        index = links.index(self)
        target = index + (-1 if direction == "up" else 1)
        if not 0 <= target < len(links):
            return
        links[index], links[target] = links[target], links[index]
        for position, link in enumerate(links, start=1):
            link.position = position
        Link.objects.bulk_update(links, ["position"])
