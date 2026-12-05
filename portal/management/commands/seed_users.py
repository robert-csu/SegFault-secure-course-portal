from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from datetime import timedelta
from django.utils import timezone
from portal.models import Assignment

USERS = [('user1', 'password1'), ('user2', 'password2')]
ADMIN = [('admin', 'adminpassword')]
class Command(BaseCommand):
    def handle(self, *args, **options):
        User = get_user_model()
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        user_group, _ = Group.objects.get_or_create(name='User')

        for username, password in USERS:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f"Created {username}"))
            else:
                self.stdout.write(f"{username} already exists, skipping")
            user.groups.add(user_group)

        for username, password in ADMIN:
            user, created = User.objects.get_or_create(username=username, defaults={'is_staff': True})
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f"Created {username}"))
            else:
                self.stdout.write(f"{username} already exists, skipping")
            user.groups.add(admin_group)

        # One sample assignment so students have something to submit right away
        if not Assignment.objects.exists():
            Assignment.objects.create(
                title="Assignment 1: Secure Sessions",
                description="Explain in a few sentences why session IDs must be rotated at login.",
                due_date=timezone.now() + timedelta(days=14),
            )
            self.stdout.write(self.style.SUCCESS("Created sample assignment"))
