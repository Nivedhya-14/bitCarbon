from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPERADMIN = 'superadmin', 'Super Admin'
        ADMINISTRATOR = 'administrator', 'Administrator'
        PARTNER = 'partner', 'Partner'
        USER = 'user', 'User'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    wallet_address = models.CharField(max_length=42, blank=True)