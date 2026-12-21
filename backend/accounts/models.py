from django.conf import settings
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


class AuditLog(models.Model):
    """Every important action in the system is written here for the superadmin."""
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.SET_NULL, related_name='audit_logs')
    actor_name = models.CharField(max_length=150, blank=True)  # kept even if the user is deleted
    action = models.CharField(max_length=40, db_index=True)
    detail = models.CharField(max_length=500, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.created_at:%Y-%m-%d %H:%M} {self.actor_name} {self.action}'


class ContactMessage(models.Model):
    """A message sent from the public Contact page."""
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=150, blank=True)
    message = models.TextField()
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    emailed = models.BooleanField(default=False)          # was a copy emailed to the team?
    email_error = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} <{self.email}>: {self.subject or "(no subject)"}'
