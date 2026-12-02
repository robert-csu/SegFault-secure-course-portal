"""
URL configuration for the course portal.
Django's built-in /admin/ panel is intentionally removed.
"""

from django.urls import include, path

urlpatterns = [
    path("", include("portal.urls")),
]