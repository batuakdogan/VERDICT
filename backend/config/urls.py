from django.urls import path

from workspaces import views

urlpatterns = [
    path("health/", views.health),
    path("api/v1/demo/sessions/", views.start),
    path("api/v1/workspaces/current/", views.current),
]
