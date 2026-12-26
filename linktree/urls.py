from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("users.urls")),
    path("", include("pages.urls")),
]

handler404 = "pages.views.not_found"
handler500 = "pages.views.server_error"
