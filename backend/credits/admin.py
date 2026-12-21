from django.contrib import admin

from .models import CCURequest, Retirement, ContactMessage

admin.site.register(CCURequest)
admin.site.register(Retirement)

@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at')

