from django.conf import settings
from django.contrib.auth import logout
from django.utils import timezone

class AbsoluteSessionTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            login_time = request.session.get("login_time")
            current_time = timezone.now().timestamp()

            # Fail closed: a session with no login time is treated as expired
            if login_time is None or current_time - login_time > settings.SESSION_ABSOLUTE_TIMEOUT:
                # logout() deletes the session row and makes request.user anonymous
                logout(request)

        response = self.get_response(request)
        return response