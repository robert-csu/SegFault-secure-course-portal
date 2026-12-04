from django.shortcuts import render
from django.contrib.auth.decorators import login_not_required

@login_not_required
def home(request):
    """Public landing page. Placeholder until Task 2 adds login."""
    return render(request, "portal/home.html")