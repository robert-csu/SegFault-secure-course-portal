from django.utils import timezone
from django.dispatch import receiver
from django.contrib.auth.signals import user_logged_in

@receiver(user_logged_in)
def receives_signal(sender, request, user, **kwargs):
    request.session["login_time"] = timezone.now().timestamp()