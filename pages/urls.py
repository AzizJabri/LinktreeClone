from django.urls import path, re_path

from . import views

board = "dashboard/<slug:slug>/"

urlpatterns = [
    path("", views.index, name="index"),
    path("healthz", views.healthz, name="healthz"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/new/", views.page_create, name="page_create"),
    path(board, views.page_edit, name="page_edit"),
    path(board + "details/", views.page_details, name="page_details"),
    path(board + "colours/", views.page_theme, name="page_theme"),
    path(board + "delete/", views.page_delete, name="page_delete"),
    path(board + "links/", views.link_create, name="link_create"),
    path(board + "links/<int:pk>/", views.link_update, name="link_update"),
    path(board + "links/<int:pk>/delete/", views.link_delete, name="link_delete"),
    re_path(
        r"^dashboard/(?P<slug>[-\w]+)/links/(?P<pk>\d+)/(?P<direction>up|down)/$",
        views.link_move,
        name="link_move",
    ),
    # Public boards sit at the root, so they come last.
    path("<slug:slug>/", views.page_detail, name="page_detail"),
    path("<slug:slug>/go/<int:pk>/", views.link_go, name="link_go"),
    path("<slug:slug>/poster/", views.poster, name="poster"),
]
