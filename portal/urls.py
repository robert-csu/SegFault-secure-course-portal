from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView
from . import views
from .forms import CustomAuthenticationForm

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", LoginView.as_view(template_name="portal/login.html", authentication_form=CustomAuthenticationForm), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
]

