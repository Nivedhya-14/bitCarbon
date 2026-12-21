from django.conf import settings
from django.db import models


class CCURequest(models.Model):
    STANDARDS = [
        ('verra', 'Verra VCS'),
        ('gold', 'Gold Standard'),
        ('acr', 'American Carbon Registry'),
        ('car', 'Climate Action Reserve'),
    ]
    STATUS = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ccu_requests')
    wallet_address = models.CharField(max_length=42)
    serial_number = models.CharField(max_length=100)
    standard = models.CharField(max_length=10, choices=STANDARDS)
    project_id = models.CharField(max_length=100)
    vintage_year = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default='pending')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name='reviews')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.serial_number} ({self.status})'


# ---------- RETIREMENT MODEL ----------
class Retirement(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='retirements')
    amount = models.DecimalField(max_digits=18, decimal_places=4)
    equivalent_ccu = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    tx_hash = models.CharField(max_length=66, blank=True, help_text='Polygon on-chain transaction hash')
    reason = models.CharField(max_length=150, blank=True)
    reason_document = models.FileField(upload_to='retirement_docs/', blank=True, null=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.username} - {self.amount} BCOX ({self.reason or "No reason"})'


# ---------- CONTACT FORM MODEL ----------
class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200, blank=True)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.email}) - {self.created_at.strftime("%Y-%m-%d %H:%M")}'
