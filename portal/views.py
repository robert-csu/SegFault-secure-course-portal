from django.shortcuts import render


def home(request):
    """Public landing page. Placeholder until Task 2 adds login."""
    return render(request, "portal/home.html")