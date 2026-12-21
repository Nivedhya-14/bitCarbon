"""MetaMask wallet linking: the user proves they own the wallet by signing a message."""
import re
import secrets

from django.core.cache import cache
from eth_account import Account
from eth_account.messages import encode_defunct
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .audit import log
from .models import User

ADDRESS = re.compile(r'0x[a-fA-F0-9]{40}')


def _message(user, address, nonce):
    return ('Link this wallet to my BitCarbon account.\n'
            f'Account: {user.username}\n'
            f'Wallet: {address.lower()}\n'
            f'Nonce: {nonce}')


@api_view(['POST'])
def nonce(request):
    """Step 1: the server creates a one-time message for the wallet to sign."""
    address = (request.data.get('address') or '').strip()
    if not ADDRESS.fullmatch(address):
        return Response({'detail': 'Invalid wallet address.'}, status=400)
    n = secrets.token_hex(16)
    cache.set(f'walletnonce:{request.user.id}', n, 300)  # valid for 5 minutes
    return Response({'message': _message(request.user, address, n)})


@api_view(['POST'])
def link(request):
    """Step 2: verify the signature, then save the wallet on the account."""
    address = (request.data.get('address') or '').strip()
    signature = request.data.get('signature') or ''
    if not ADDRESS.fullmatch(address):
        return Response({'detail': 'Invalid wallet address.'}, status=400)

    key = f'walletnonce:{request.user.id}'
    n = cache.get(key)
    if not n:
        return Response({'detail': 'The signing request expired. Please try again.'}, status=400)
    try:
        signer = Account.recover_message(
            encode_defunct(text=_message(request.user, address, n)), signature=signature)
    except Exception:
        return Response({'detail': 'Invalid signature.'}, status=400)
    if signer.lower() != address.lower():
        return Response({'detail': 'The signature does not match this wallet.'}, status=400)
    if User.objects.filter(wallet_address__iexact=address).exclude(pk=request.user.pk).exists():
        return Response({'detail': 'This wallet is already linked to another account.'}, status=400)

    cache.delete(key)  # one-time use
    request.user.wallet_address = address
    request.user.save(update_fields=['wallet_address'])
    log(request, 'wallet_link', f'Linked wallet {address}')
    return Response({'wallet': address})
