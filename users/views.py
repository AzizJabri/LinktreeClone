from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.cache import cache_control
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_safe

from . import limits
from .forms import LoginForm, ProfileForm, RegisterForm, ResetForm
from .models import Photo


class LoginView(auth_views.LoginView):
    template_name = "users/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


@sensitive_post_parameters()
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ip = limits.client_ip(request)
        if ip and limits.blocked("register-ip", ip):
            form.add_error(None, "Too many new accounts from your network. Try again in an hour.")
            return render(request, "users/register.html", {"form": form})
        if ip:
            limits.hit("register-ip", ip)
        login(request, form.save())
        messages.success(request, "You're in. Let's put up your first board.")
        return redirect("page_create")
    return render(request, "users/register.html", {"form": form})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("profile")
    # A rejected username must not show up in the header as if it had been saved.
    request.user.profile.refresh_from_db()
    return render(request, "users/profile.html", {"form": form})


@require_safe
@cache_control(public=True, max_age=31536000, immutable=True)
def avatar(request, pk):
    photo = get_object_or_404(Photo, profile_id=pk)
    return HttpResponse(bytes(photo.data), content_type="image/webp")


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "users/password_change.html"
    success_url = reverse_lazy("profile")

    def form_valid(self, form):
        messages.success(self.request, "Password changed.")
        return super().form_valid(form)


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "users/password_reset.html"
    email_template_name = "users/password_reset_email.txt"
    subject_template_name = "users/password_reset_subject.txt"
    form_class = ResetForm

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "ip": limits.client_ip(self.request)}

    def post(self, request, *args, **kwargs):
        if not settings.EMAIL_ENABLED:
            return self.get(request, *args, **kwargs)
        return super().post(request, *args, **kwargs)
