from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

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