from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('BitCarbon', {'fields': ('role', 'wallet_address')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('BitCarbon', {'fields': ('role', 'wallet_address')}),)
    list_display = ('username', 'email', 'role', 'is_active')
    list_filter = ('role', 'is_active')


from .models import AuditLog  # noqa: E402


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor_name', 'action', 'detail', 'ip')
    list_filter = ('action',)
    search_fields = ('actor_name', 'detail')


from .models import ContactMessage  # noqa: E402


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'name', 'email', 'subject', 'emailed', 'is_read')
    list_filter = ('is_read', 'emailed')
    search_fields = ('name', 'email', 'subject', 'message')
