from django.urls import path

from . import views

urlpatterns = [
    path("catalog/", views.catalog),
    path("samples/<slug:key>/", views.select),
    path("<uuid:doc_id>/", views.details),
    path("<uuid:doc_id>/status/", views.status),
    path("<uuid:doc_id>/clauses/", views.clauses),
    path("<uuid:doc_id>/clauses/<int:position>/source/", views.source),
    path("<uuid:doc_id>/search/", views.lookup),
]
