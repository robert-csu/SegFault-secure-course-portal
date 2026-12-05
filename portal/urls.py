from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView
from . import views
from .forms import CustomAuthenticationForm

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("assignments/", views.assignment_list, name="assignment_list"),
    path("assignments/<int:assignment_id>/submit/", views.submit, name="submit"),
    path("submissions/<int:pk>/", views.submission_detail, name="submission_detail"),
    path("submissions/<int:pk>/edit/", views.submission_edit, name="submission_edit"),
    path("submissions/<int:pk>/delete/", views.submission_delete, name="submission_delete"),
    path("login/", LoginView.as_view(template_name="portal/login.html", authentication_form=CustomAuthenticationForm), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),

    # Instructor pages
    path("instructor/", views.instructor_dashboard, name="instructor_dashboard"),
    path("instructor/submissions/<int:pk>/grade/", views.instructor_grade_submission, name="instructor_grade_submission"),
    path("instructor/assignments/create/", views.instructor_create_assignment, name="instructor_create_assignment"),
    path("instructor/students/", views.instructor_manage_students, name="instructor_manage_students"),
    path("instructor/students/<int:user_id>/toggle/", views.instructor_toggle_student, name="instructor_toggle_student"),
]
