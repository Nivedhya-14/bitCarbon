from decimal import Decimal
import logging
import time
from django.conf import settings
from django.core.cache import cache
from django.db.models import Sum
from web3 import Web3

logger = logging.getLogger(__name__)

BCOX_CONTRACT = '0x20FFBDA000DB56b3EA71EeB5B976c1E111E498d9'
ZERO_ADDRESS_TOPIC = '0x' + '0' * 64
TRANSFER_EVENT_TOPIC = Web3.keccak(text='Transfer(address,address,uint256)').hex()
if not TRANSFER_EVENT_TOPIC.startswith('0x'):
    TRANSFER_EVENT_TOPIC = '0x' + TRANSFER_EVENT_TOPIC

BURN_VIEW_SELECTORS = (
    Web3.keccak(text='totalBurned()')[:4].hex(),
    Web3.keccak(text='totalRetired()')[:4].hex(),
)

DEFAULT_AMOY_RPCS = [
    'https://polygon-amoy-bor-rpc.publicnode.com',
    'https://rpc-amoy.polygon.technology',
    'https://polygon-amoy.drpc.org',
]

CACHE_KEY_TOTAL_RETIRED = 'bcox:onchain_total_retired'
CACHE_KEY_DEPLOY_BLOCK = 'bcox:deploy_block'


def _rpc_urls():
    custom = getattr(settings, 'POLYGON_AMOY_RPC', None)
    urls = [custom] if custom else []
    for u in DEFAULT_AMOY_RPCS:
        if u not in urls:
            urls.append(u)
    return urls


def _get_web3():
    for url in _rpc_urls():
        try:
            w3 = Web3(Web3.HTTPProvider(url, request_kwargs={'timeout': 6}))
            if w3.is_connected():
                return w3
        except Exception:
            continue
    return None


def _to_bcox(wei_value):
    return Decimal(wei_value) / Decimal(10 ** 18)


def _find_deploy_block(w3, contract, latest_block):
    """Binary-search the contract deployment block and cache it."""
    cached = cache.get(CACHE_KEY_DEPLOY_BLOCK)
    if cached is not None:
        return int(cached)

    lo, hi = 0, latest_block
    while lo < hi:
        mid = (lo + hi) // 2
        try:
            code = w3.eth.get_code(contract, block_identifier=mid)
        except Exception:
            # Pruned/non-archive RPC: scan recent 50k blocks (~1-2 days on Amoy)
            return max(0, latest_block - 50_000)
        if code and len(code) > 0:
            hi = mid
        else:
            lo = mid + 1

    cache.set(CACHE_KEY_DEPLOY_BLOCK, lo, timeout=60 * 60 * 24 * 7)
    return lo


def _get_logs_chunked(w3, contract, start_block, latest_block):
    """Fetch ERC-20 Transfer(..., 0x0) logs, shrinking chunk size if RPC rejects range."""
    total_wei = 0
    chunk = 10_000
    frm = start_block
    while frm <= latest_block:
        to = min(frm + chunk - 1, latest_block)
        try:
            logs = w3.eth.get_logs({
                'address': contract,
                'fromBlock': frm,
                'toBlock': to,
                'topics': [TRANSFER_EVENT_TOPIC, None, ZERO_ADDRESS_TOPIC],
            })
            total_wei += sum(int.from_bytes(bytes(log['data']), 'big') for log in logs)
            frm = to + 1
        except Exception as e:
            if chunk > 1_000:
                chunk = max(1_000, chunk // 2)
                continue
            raise e
    return total_wei


def fetch_onchain_burned_bcox():
    """Read total burned BCOX directly from Polygon Amoy.

    Tries contract view functions (`totalBurned()`, `totalRetired()`) first,
    then falls back to summing ERC-20 `Transfer(..., 0x0)` burn logs.
    Returns a Decimal on success, or None if all RPCs fail.
    """
    contract = Web3.to_checksum_address(BCOX_CONTRACT)

    for url in _rpc_urls():
        try:
            w3 = Web3(Web3.HTTPProvider(url, request_kwargs={'timeout': 6}))
            if not w3.is_connected():
                continue

            # 1. Try direct contract view functions if present
            for sel in BURN_VIEW_SELECTORS:
                data_hex = sel if sel.startswith('0x') else '0x' + sel
                try:
                    raw = w3.eth.call({'to': contract, 'data': data_hex})
                    if raw and len(raw) == 32:
                        return _to_bcox(int.from_bytes(raw, 'big'))
                except Exception:
                    continue

            # 2. Sum ERC-20 Transfer(from, 0x0, value) burn events
            latest = w3.eth.block_number
            start_block = _find_deploy_block(w3, contract, latest)
            total_wei = _get_logs_chunked(w3, contract, start_block, latest)
            return _to_bcox(total_wei)
        except Exception as e:
            logger.warning('Polygon Amoy RPC %s failed for burned BCOX: %s', url, e)
            continue

    return None


def get_total_retired_bcox():
    """Return actual on-chain burned BCOX (cached briefly), falling back to
    verified DB retirements (those with a recorded tx_hash)."""
    cached = cache.get(CACHE_KEY_TOTAL_RETIRED)
    if cached is not None:
        return Decimal(str(cached))

    onchain = fetch_onchain_burned_bcox()
    if onchain is not None:
        cache.set(CACHE_KEY_TOTAL_RETIRED, str(onchain), timeout=20)
        return onchain

    from .models import Retirement
    verified_sum = (
        Retirement.objects.exclude(tx_hash='').aggregate(s=Sum('amount'))['s'] or 0
    )
    return Decimal(verified_sum)


def invalidate_total_retired_cache():
    cache.delete(CACHE_KEY_TOTAL_RETIRED)


def get_onchain_balance(wallet_address):
    """Read actual on-chain BCOX balanceOf(wallet_address) from Polygon Amoy.

    Returns a Decimal on success, or None if wallet_address is invalid or RPC fails.
    """
    addr = (wallet_address or '').strip()
    if not addr or not Web3.is_address(addr):
        return None

    cache_key = f'bcox:onchain_balance:{addr.lower()}'
    cached = cache.get(cache_key)
    if cached is not None:
        return Decimal(str(cached))

    w3 = _get_web3()
    if not w3:
        return None

    try:
        contract = Web3.to_checksum_address(BCOX_CONTRACT)
        clean_addr = addr.lower().replace('0x', '').rjust(64, '0')
        raw = w3.eth.call({'to': contract, 'data': '0x70a08231' + clean_addr})
        if raw and len(raw) == 32:
            bal = _to_bcox(int.from_bytes(raw, 'big'))
            cache.set(cache_key, str(bal), timeout=15)
            return bal
    except Exception:
        pass
    return None


def invalidate_balance_cache(wallet_address):
    addr = (wallet_address or '').strip().lower()
    if addr:
        cache.delete(f'bcox:onchain_balance:{addr}')


def verify_burn_tx(tx_hash):
    """Wait briefly for a Polygon Amoy burn transaction receipt and verify it succeeded.

    Returns (status_str, error_message):
      - ('Success', None) if mined with status == 1
      - ('Failed', '...') if mined with status == 0
      - ('Pending', None) if RPC is unreachable or tx is still pending
    """
    w3 = _get_web3()
    if not w3:
        return 'Pending', None

    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        try:
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            if receipt is not None:
                if receipt.status == 1:
                    return 'Success', None
                return 'Failed', 'On-chain burn transaction failed (reverted).'
        except Exception:
            pass
        time.sleep(1.5)

    return 'Pending', None
