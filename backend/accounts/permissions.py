from rest_framework.permissions import BasePermission

ADMIN_ROLES = ('superadmin', 'administrator', 'partner')


class IsAdminRole(BasePermission):
    """superadmin, administrator and partner share the admin pages."""

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role in ADMIN_ROLES)
