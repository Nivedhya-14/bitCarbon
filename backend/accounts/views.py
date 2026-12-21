import re

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from rest_framework.authtoken.models import Token
from rest_framework.decorators import (api_view, authentication_classes, permission_classes,
                                       throttle_classes)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .audit import log
from .models import User


class RegisterThrottle(AnonRateThrottle):
    rate = '10/hour'  # limit sign-ups per IP address


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(
        username=request.data.get('username', ''),
        password=request.data.get('password', ''),
    )
    if not user:
        log(request, 'login_failed', 'Wrong username or password',
            actor_name=str(request.data.get('username', ''))[:150])
        return Response({'detail': 'Incorrect username or password.'}, status=400)
    token, _ = Token.objects.get_or_create(user=user)
    log(request, 'login', f'Signed in as {user.role}', actor=user)
    return Response({
        'token': token.key,
        'username': user.username,
        'role': user.role,
        'wallet': user.wallet_address,
    })


@api_view(['POST'])
def logout(request):
    log(request, 'logout')
    Token.objects.filter(user=request.user).delete()
    return Response({'detail': 'Logged out.'})


@api_view(['GET'])
def me(request):
    u = request.user
    return Response({'username': u.username, 'role': u.role, 'wallet': u.wallet_address})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register(request):
    """Public sign-up. The role is ALWAYS 'user'; nobody can pick a role here."""
    d = request.data
    username = (d.get('username') or '').strip()
    email = (d.get('email') or '').strip()
    wallet = (d.get('wallet') or '').strip()
    password = d.get('password') or ''
    confirm = d.get('confirm') or ''

    errors = {}
    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,30}', username):
        errors['username'] = ['Username must be 3-30 characters: letters, numbers, _ . -']
    elif User.objects.filter(username__iexact=username).exists():
        errors['username'] = ['This username is already taken.']
    if email:
        try:
            validate_email(email)
        except ValidationError:
            errors['email'] = ['Enter a valid email address.']
    if wallet and not re.fullmatch(r'0x[a-fA-F0-9]{40}', wallet):
        errors['wallet'] = ['Enter a valid wallet address (0x + 40 hex characters).']
    if password != confirm:
        errors['confirm'] = ['Passwords do not match.']
    else:
        try:
            validate_password(password, user=User(username=username, email=email))
        except ValidationError as e:
            errors['password'] = list(e.messages)
    if errors:
        return Response(errors, status=400)

    user = User.objects.create_user(username=username, email=email, password=password,
                                    role='user', wallet_address=wallet)
    token, _ = Token.objects.get_or_create(user=user)
    log(request, 'register', 'New account created (self sign-up)', actor=user)
    return Response({'token': token.key, 'username': user.username, 'role': user.role,
                     'wallet': user.wallet_address}, status=201)
