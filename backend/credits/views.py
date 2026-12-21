from decimal import Decimal
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.audit import log
from accounts.permissions import IsAdminRole
from .chain import (
    get_onchain_balance,
    get_total_retired_bcox,
    invalidate_balance_cache,
    invalidate_total_retired_cache,
)
from .models import CCURequest, Retirement, ContactMessage
from .serializers import CCURequestSerializer, RetirementSerializer


def _sum(qs, field):
    return qs.aggregate(s=Sum(field))['s'] or 0


def balance_for(user):
    onchain = get_onchain_balance(getattr(user, 'wallet_address', ''))
    if onchain is not None:
        return onchain
    approved = _sum(CCURequest.objects.filter(user=user, status='approved'), 'quantity')
    retired = _sum(Retirement.objects.filter(user=user).exclude(tx_hash=''), 'amount')
    return Decimal(approved) - Decimal(retired)

# ---------- USER endpoints (any logged-in account) ----------

@api_view(['GET'])
def my_stats(request):
    all_deposited = _sum(CCURequest.objects.filter(status='approved'), 'quantity')
    all_retired = get_total_retired_bcox()
    return Response({
        'balance': float(balance_for(request.user)),
        'total_deposited': float(all_deposited),
        'total_retired': float(all_retired),
        'circulating': float(Decimal(all_deposited) - Decimal(all_retired)),
    })


class MyRequests(generics.ListCreateAPIView):
    serializer_class = CCURequestSerializer

    def get_queryset(self):
        return CCURequest.objects.filter(user=self.request.user).order_by('-created_at')

    def perform_create(self, serializer):
        obj = serializer.save(user=self.request.user)
        log(self.request, 'ccu_submit', f'{obj.serial_number} · {obj.quantity} CCU · {obj.get_standard_display()}')


@api_view(['POST'])
def retire(request):
    ser = RetirementSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    with transaction.atomic():
        if ser.validated_data['amount'] > balance_for(request.user):
            return Response({'detail': 'Amount exceeds your BCOX balance.'}, status=400)
        ser.save(user=request.user)
        log(request, 'retire', f"{ser.validated_data['amount']} BCOX retired")
    invalidate_total_retired_cache()
    invalidate_balance_cache(getattr(request.user, 'wallet_address', ''))
    # After committing, return extra info for the frontend
    new_balance = float(balance_for(request.user))
    contract_addr = '0x20FFBDA000DB56b3EA71EeB5B976c1E111E498d9'
    response_data = ser.data.copy()
    response_data.update({
        'balance': new_balance,
        'contract_address': contract_addr,
        'tx_status': ser.data.get('tx_status'),
    })
    return Response(response_data, status=201)


@api_view(['GET'])
def activity(request):
    items = []
    for r in CCURequest.objects.filter(user=request.user):
        items.append({'type': 'deposit', 'status': r.status, 'amount': r.quantity,
                      'ref': r.serial_number, 'time': r.created_at})
    for t in Retirement.objects.filter(user=request.user):
        items.append({'type': 'retire', 'status': 'done', 'amount': float(t.amount),
                      'ref': t.note, 'time': t.created_at})
    items.sort(key=lambda x: x['time'], reverse=True)
    return Response(items[:50])

# ---------- ADMIN endpoints (superadmin / administrator / partner) ----------

@api_view(['GET'])
@permission_classes([IsAdminRole])
def admin_stats(request):
    def count(s):
        return CCURequest.objects.filter(status=s).count()
    return Response({'pending': count('pending'), 'approved': count('approved'),
                     'rejected': count('rejected')})


class AdminRequests(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = CCURequestSerializer

    def get_queryset(self):
        qs = CCURequest.objects.select_related('user').order_by('-created_at')
        s = self.request.query_params.get('status')
        return qs.filter(status=s) if s else qs


@api_view(['POST'])
@permission_classes([IsAdminRole])
def review(request, pk, action):
    if action not in ('approve', 'reject'):
        return Response({'detail': 'Invalid action.'}, status=400)
    obj = get_object_or_404(CCURequest, pk=pk)
    if obj.status != 'pending':
        return Response({'detail': 'This request was already reviewed.'}, status=400)
    obj.status = 'approved' if action == 'approve' else 'rejected'
    obj.reviewed_by = request.user
    obj.reviewed_at = timezone.now()
    obj.rejection_reason = (request.data.get('reason') or '')[:255]
    obj.save()
    log(request, 'ccu_' + action,
        f'{obj.serial_number} · {obj.quantity} CCU · user {obj.user.username}'
        + (f' · reason: {obj.rejection_reason}' if obj.rejection_reason else ''))
    return Response(CCURequestSerializer(obj).data)


# ---------- PUBLIC CONTACT ENDPOINT ----------

@api_view(['POST'])
@permission_classes([AllowAny])
def contact_submit(request):
    name = (request.data.get('name') or '').strip()
    email = (request.data.get('email') or '').strip()
    subject = (request.data.get('subject') or 'General Inquiry').strip()
    message = (request.data.get('message') or '').strip()

    if not name or not email or not message:
        return Response(
            {'error': 'Name, email, and message are required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 1. Save to SQLite Database
    ContactMessage.objects.create(
        name=name,
        email=email,
        subject=subject,
        message=message
    )

    # 2. Notification to BitCarbon Admin / Team
    email_body = f"""New Contact Inquiry Received from BitCarbon Website

--------------------------------------------------
Name:    {name}
Email:   {email}
Subject: {subject}
--------------------------------------------------

Message:
{message}

--------------------------------------------------
"""
    try:
        # Admin recipients: both company email and sending Gmail
        admin_recipients = [ 'bitcarbon.capnex@gmail.com']
        send_mail(
            subject=f"[BitCarbon Contact] {subject or 'New Inquiry'}",
            message=email_body,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
            recipient_list=admin_recipients,
            fail_silently=False,
        )

        # 3. Confirmation email to the visitor who submitted the form
        if email:
            confirmation_body = f"""Hello {name},

Thank you for reaching out to bitCarbon (BCOX)!

We have received your message regarding:
"{subject or 'General Inquiry'}"

Our team at CapNex is reviewing your inquiry and will respond to you shortly.

--------------------------------------------------
Your Submitted Message:
{message}
--------------------------------------------------

Best regards,
The bitCarbon Team
CapNex Digitech India Private Limited
"""
            send_mail(
                subject="Thank you for contacting bitCarbon (BCOX)",
                message=confirmation_body,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
                recipient_list=[email],
                fail_silently=False,
            )
    except Exception as e:
        print("Email sending error:", e)

    return Response({
        'ok': True,
        'message': 'Thank you! Your message has been received.'
    })
