from django.urls import path

from . import views

urlpatterns = [
    path("playbooks/", views.playbooks),
    path("reviews/", views.create),
    path("playground/", views.create, {"playground": True}),
    path("reviews/<uuid:run_id>/status/", views.read),
    path("reviews/<uuid:run_id>/findings/", views.read, {"section": "findings"}),
    path("reviews/<uuid:run_id>/evidence/<slug:rule>/", views.read),
    path("reviews/<uuid:run_id>/recalculate/", views.recalculate),
]
