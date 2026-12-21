import ipaddress

from .models import AuditLog


def client_ip(request):
    raw = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() \
        or request.META.get('REMOTE_ADDR', '')
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None


def log(request, action, detail='', actor=None, actor_name=''):
    """Write one audit entry. `actor` can be passed when request.user is not logged in yet."""
    user = actor or getattr(request, 'user', None)
    if user is not None and not getattr(user, 'is_authenticated', False):
        user = None
    AuditLog.objects.create(
        actor=user,
        actor_name=(user.username if user else actor_name)[:150],
        action=action,
        detail=str(detail)[:500],
        ip=client_ip(request),
    )
