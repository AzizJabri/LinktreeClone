from django import forms

from .links import normalize_target
from .models import Link, Page, hex_color
from .themes import CUSTOM, contrast


class PageForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = ["title", "slug", "tagline"]
        labels = {"title": "Headline", "slug": "Address", "tagline": "Small print"}
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Mina plays the cello", "autocomplete": "off"}),
            "slug": forms.TextInput(
                attrs={"placeholder": "mina", "autocomplete": "off", "autocapitalize": "none", "spellcheck": "false"}
            ),
            "tagline": forms.TextInput(attrs={"placeholder": "Lessons, gigs and sheet music", "autocomplete": "off"}),
        }

    def clean_slug(self):
        return self.cleaned_data["slug"].lower()


class ThemeForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = ["theme", "paper_color", "ink_color", "accent_color"]
        labels = {"paper_color": "Paper", "ink_color": "Ink", "accent_color": "Loud colour"}
        widgets = {
            name: forms.TextInput(attrs={"type": "color"})
            for name in ("paper_color", "ink_color", "accent_color")
        }

    def clean(self):
        data = super().clean()
        # These run before the model's own validators, and contrast() needs real colours.
        for name in ("paper_color", "ink_color", "accent_color"):
            try:
                hex_color(data.get(name, ""))
            except forms.ValidationError as error:
                self.add_error(name, error)
        paper, ink = data.get("paper_color"), data.get("ink_color")
        if data.get("theme") == CUSTOM and paper and ink and contrast(paper, ink) < 4.5:
            raise forms.ValidationError(
                "That ink is hard to read on that paper. Pick a darker or lighter one.",
                code="low_contrast",
            )
        return data


class LinkForm(forms.ModelForm):
    url = forms.CharField(
        label="Goes to",
        max_length=500,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Website, email or phone number",
                "autocomplete": "off",
                "autocapitalize": "none",
                "spellcheck": "false",
            }
        ),
    )

    class Meta:
        model = Link
        fields = ["name", "url", "is_loud", "is_visible"]
        labels = {"name": "Label", "is_loud": "Print it loud", "is_visible": "Show on the board"}
        widgets = {"name": forms.TextInput(attrs={"placeholder": "Book a lesson", "autocomplete": "off"})}

    def clean_url(self):
        return normalize_target(self.cleaned_data["url"])


class NewLinkForm(LinkForm):
    class Meta(LinkForm.Meta):
        fields = ["name", "url", "is_loud"]
