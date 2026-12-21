from django.core.management.base import BaseCommand

from accounts.models import User

# username, password, role   <-- CHANGE THESE PASSWORDS before going live
USERS = [
    ('superadmin',    'SuperAdmin@123',    'superadmin'),
    ('administrator', 'Administrator@123', 'administrator'),
    ('partner',       'Partner@123',       'partner'),
    ('user',          'User@123',          'user'),
]


class Command(BaseCommand):
    help = 'Create or update the 4 role-based accounts'

    def handle(self, *args, **kwargs):
        for username, password, role in USERS:
            u, created = User.objects.get_or_create(username=username, defaults={'role': role})
            u.role = role
            u.set_password(password)
            if role == 'superadmin':  # only the superadmin can enter /django-admin/
                u.is_staff = True
                u.is_superuser = True
            u.save()
            self.stdout.write(f"{'created' if created else 'updated'}: {username} ({role})")
