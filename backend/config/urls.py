from django.urls import include, path

from workspaces import views

urlpatterns = [
    path("api/v1/", include("reviews.urls")),
    path("api/v1/documents/", include("documents.urls")),
    path("health/", views.health),
    path("api/v1/demo/sessions/", views.start),
    path("api/v1/workspaces/current/", views.current),
]
