"""Superadmin-only API: full control and visibility over everything."""
import re
from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Count, Max, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from credits.chain import get_onchain_balance, get_total_retired_bcox
from credits.models import CCURequest, Retirement
from credits.serializers import CCURequestSerializer
from .audit import log
from .models import AuditLog, User

ROLES = [r[0] for r in User.Role.choices]


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == 'superadmin')


def _sum(qs, field):
    return qs.aggregate(s=Sum(field))['s'] or 0


def audit_dict(a):
    return {'id': a.id, 'time': a.created_at, 'actor': a.actor_name,
            'role': a.actor.role if a.actor_id else None,
            'action': a.action, 'detail': a.detail, 'ip': a.ip}


def user_dict(u):
    return {'id': u.id, 'username': u.username, 'email': u.email, 'role': u.role,
            'wallet': u.wallet_address, 'is_active': u.is_active,
            'joined': u.date_joined, 'last_login': u.last_login}


def balance_of(u):
    dep = _sum(CCURequest.objects.filter(user=u, status='approved'), 'quantity')
    ret = _sum(Retirement.objects.filter(user=u).exclude(tx_hash=''), 'amount')
    onchain = get_onchain_balance(getattr(u, 'wallet_address', ''))
    bal = float(onchain) if onchain is not None else float(Decimal(dep) - Decimal(ret))
    return float(dep), float(ret), bal


def sync_staff_flags(u):
    """Superadmins can also open /django-admin/; everyone else cannot."""
    is_super = u.role == 'superadmin'
    u.is_staff = is_super
    u.is_superuser = is_super


def check_password_rules(password, user):
    try:
        validate_password(password, user=user)
    except ValidationError as e:
        return list(e.messages)
    return []


# ---------------- overview ----------------

@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def overview(request):
    dep = _sum(CCURequest.objects.filter(status='approved'), 'quantity')
    ret = get_total_retired_bcox()
    return Response({
        'users_total': User.objects.count(),
        'inactive': User.objects.filter(is_active=False).count(),
        'roles': {r: User.objects.filter(role=r).count() for r in ROLES},
        'requests': {s: CCURequest.objects.filter(status=s).count()
                     for s in ('pending', 'approved', 'rejected')},
        'total_deposited': float(dep),
        'total_retired': float(ret),
        'circulating': float(Decimal(dep) - Decimal(ret)),
        'recent': [audit_dict(a) for a in AuditLog.objects.select_related('actor')[:10]],
    })


# ---------------- users ----------------

@api_view(['GET', 'POST'])
@permission_classes([IsSuperAdmin])
def users(request):
    if request.method == 'POST':
        d = request.data
        username = (d.get('username') or '').strip()
        role = d.get('role') or 'user'
        email = (d.get('email') or '').strip()
        wallet = (d.get('wallet') or '').strip()
        password = d.get('password') or ''
        errors = {}
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,30}', username):
            errors['username'] = ['Username must be 3-30 characters: letters, numbers, _ . -']
        elif User.objects.filter(username__iexact=username).exists():
            errors['username'] = ['This username is already taken.']
        if role not in ROLES:
            errors['role'] = ['Invalid role.']
        if email:
            try:
                validate_email(email)
            except ValidationError:
                errors['email'] = ['Enter a valid email address.']
        if wallet and not re.fullmatch(r'0x[a-fA-F0-9]{40}', wallet):
            errors['wallet'] = ['Enter a valid wallet address (0x + 40 hex characters).']
        pw_errors = check_password_rules(password, User(username=username, email=email))
        if pw_errors:
            errors['password'] = pw_errors
        if errors:
            return Response(errors, status=400)
        u = User(username=username, email=email, role=role, wallet_address=wallet)
        u.set_password(password)
        sync_staff_flags(u)
        u.save()
        log(request, 'user_create', f'Created {username} with role {role}')
        return Response(user_dict(u), status=201)

    qs = User.objects.all().order_by('-date_joined')
    role = request.query_params.get('role')
    q = (request.query_params.get('q') or '').strip()
    if role:
        qs = qs.filter(role=role)
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(wallet_address__icontains=q))
    qs = qs.annotate(req_count=Count('ccu_requests', distinct=True))

    approved = dict(CCURequest.objects.filter(status='approved').values_list('user').annotate(s=Sum('quantity')))
    retired = dict(Retirement.objects.values_list('user').annotate(s=Sum('amount')))
    out = []
    for u in qs:
        row = user_dict(u)
        row['requests'] = u.req_count
        row['balance'] = float(Decimal(approved.get(u.id, 0)) - Decimal(retired.get(u.id, 0)))
        out.append(row)
    return Response(out)


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsSuperAdmin])
def user_detail(request, pk):
    u = get_object_or_404(User, pk=pk)
    is_self = u.pk == request.user.pk

    if request.method == 'GET':
        dep, ret, bal = balance_of(u)
        row = user_dict(u)
        row.update({
            'deposited': dep, 'retired': ret, 'balance': bal,
            'requests': CCURequestSerializer(
                CCURequest.objects.filter(user=u).select_related('reviewed_by').order_by('-created_at'),
                many=True).data,
            'retirements': [{'id': r.id, 'amount': float(r.amount), 'note': r.note, 'time': r.created_at}
                            for r in Retirement.objects.filter(user=u).order_by('-created_at')],
            'activity': [audit_dict(a) for a in
                         AuditLog.objects.filter(actor=u).select_related('actor')[:30]],
        })
        return Response(row)

    if request.method == 'DELETE':
        if is_self:
            return Response({'detail': 'You cannot delete your own account.'}, status=400)
        name, role = u.username, u.role
        u.delete()
        log(request, 'user_delete', f'Deleted {name} ({role}) and their records')
        return Response({'detail': 'User deleted.'})

    # PATCH
    d = request.data
    changes = []
    if 'role' in d and d['role'] != u.role:
        if d['role'] not in ROLES:
            return Response({'role': ['Invalid role.']}, status=400)
        if is_self:
            return Response({'detail': 'You cannot change your own role.'}, status=400)
        changes.append(f'role {u.role} -> {d["role"]}')
        u.role = d['role']
        sync_staff_flags(u)
    if 'is_active' in d and bool(d['is_active']) != u.is_active:
        if is_self:
            return Response({'detail': 'You cannot deactivate your own account.'}, status=400)
        u.is_active = bool(d['is_active'])
        changes.append('activated' if u.is_active else 'deactivated')
    if 'email' in d and (d['email'] or '').strip() != u.email:
        email = (d['email'] or '').strip()
        if email:
            try:
                validate_email(email)
            except ValidationError:
                return Response({'email': ['Enter a valid email address.']}, status=400)
        u.email = email
        changes.append('email changed')
    if 'wallet' in d and (d['wallet'] or '').strip() != u.wallet_address:
        wallet = (d['wallet'] or '').strip()
        if wallet and not re.fullmatch(r'0x[a-fA-F0-9]{40}', wallet):
            return Response({'wallet': ['Enter a valid wallet address (0x + 40 hex characters).']}, status=400)
        u.wallet_address = wallet
        changes.append('wallet changed')
    if changes:
        u.save()
        if any(c.startswith('role') or c == 'deactivated' for c in changes):
            Token.objects.filter(user=u).delete()  # force a fresh login
        log(request, 'user_update', f'{u.username}: ' + ', '.join(changes))
    return Response(user_dict(u))


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def user_password(request, pk):
    u = get_object_or_404(User, pk=pk)
    password = request.data.get('password') or ''
    errs = check_password_rules(password, u)
    if errs:
        return Response({'password': errs}, status=400)
    u.set_password(password)
    u.save()
    Token.objects.filter(user=u).delete()  # signs them out everywhere
    log(request, 'password_reset', f'Password reset for {u.username}')
    return Response({'detail': 'Password updated. The user has been signed out.'})


# ---------------- who verified what ----------------

@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def verifiers(request):
    out = []
    for u in User.objects.filter(role__in=('partner', 'administrator', 'superadmin')).order_by('role', 'username'):
        rq = CCURequest.objects.filter(reviewed_by=u)
        out.append({
            'id': u.id, 'username': u.username, 'role': u.role, 'is_active': u.is_active,
            'approved': rq.filter(status='approved').count(),
            'rejected': rq.filter(status='rejected').count(),
            'ccus_approved': _sum(rq.filter(status='approved'), 'quantity'),
            'last_review': rq.aggregate(m=Max('reviewed_at'))['m'],
        })
    return Response(out)


# ---------------- all requests / retirements / audit ----------------

@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def all_requests(request):
    qs = CCURequest.objects.select_related('user', 'reviewed_by').order_by('-created_at')
    p = request.query_params
    if p.get('status'):
        qs = qs.filter(status=p['status'])
    if p.get('reviewer'):
        qs = qs.filter(reviewed_by_id=p['reviewer'])
    if p.get('user'):
        qs = qs.filter(user_id=p['user'])
    q = (p.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(serial_number__icontains=q) | Q(project_id__icontains=q) | Q(user__username__icontains=q))
    return Response(CCURequestSerializer(qs[:500], many=True).data)


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def all_retirements(request):
    qs = Retirement.objects.select_related('user').order_by('-created_at')[:500]
    return Response([{'id': r.id, 'user': r.user.username, 'amount': float(r.amount),
                      'note': r.note, 'time': r.created_at} for r in qs])


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def audit(request):
    qs = AuditLog.objects.select_related('actor')
    p = request.query_params
    if p.get('action'):
        qs = qs.filter(action=p['action'])
    q = (p.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(actor_name__icontains=q) | Q(detail__icontains=q) | Q(ip__icontains=q))
    try:
        limit = max(1, min(int(p.get('limit', 200)), 1000))
    except ValueError:
        limit = 200
    return Response([audit_dict(a) for a in qs[:limit]])
