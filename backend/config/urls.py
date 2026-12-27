from django.urls import include, path

from evaluations import views as evaluations
from workspaces import views

urlpatterns = [
    path("api/v1/activity/", evaluations.activity),
    path("api/v1/demo/reset/", views.reset),
    path("api/v1/reviews/<uuid:run_id>/feedback/<slug:rule>/", evaluations.feedback),
    path("api/v1/feedback/<uuid:event_id>/candidate/", evaluations.nominate),
    path("api/v1/", include("reviews.urls")),
    path("api/v1/documents/", include("documents.urls")),
    path("health/", views.health),
    path("api/v1/demo/sessions/", views.start),
    path("api/v1/workspaces/current/", views.current),
]
