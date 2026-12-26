from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .images import to_avatar
from .models import Photo, Profile

User = get_user_model()


class RegisterForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django focuses the email field, but it isn't the first one here.
        self.fields["email"].widget.attrs.pop("autofocus", None)
        self.fields["first_name"].widget.attrs["autofocus"] = True
        self.fields["password1"].help_text = "At least 8 characters, and not a common one."
        self.fields["password2"].label = "Same password again"
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("There is already an account with this email.", code="unique")
        return email


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True})
    )
    error_messages = {
        "invalid_login": "That email and password don't match an account.",
        "inactive": "This account is switched off.",
    }


class ProfileForm(forms.ModelForm):
    avatar = forms.FileField(
        label="Photo", required=False, widget=forms.FileInput(attrs={"accept": "image/*"})
    )
    remove_avatar = forms.BooleanField(label="Remove the current photo", required=False)

    class Meta:
        model = Profile
        fields = ["username", "bio", "location"]
        labels = {"bio": "About you", "location": "Country"}
        widgets = {"bio": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].choices = [
            ("", "Keep it to myself"),
            *[choice for choice in self.fields["location"].choices if choice[0] not in ("", "NONE")],
        ]
        if not self.instance.avatar_url:
            del self.fields["remove_avatar"]

    def clean_avatar(self):
        upload = self.cleaned_data["avatar"]
        return to_avatar(upload) if upload else None

    def save(self, commit=True):
        profile = super().save(commit)
        data = self.cleaned_data.get("avatar")
        if data:
            Photo.objects.update_or_create(profile=profile, defaults={"data": data})
        elif self.cleaned_data.get("remove_avatar"):
            Photo.objects.filter(profile=profile).delete()
        return profile
