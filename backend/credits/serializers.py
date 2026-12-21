import re
from rest_framework import serializers
from .models import CCURequest, Retirement


class CCURequestSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    standard_label = serializers.CharField(source='get_standard_display', read_only=True)
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CCURequest
        fields = '__all__'
        read_only_fields = (
            'user', 'status', 'reviewed_by', 'reviewed_at',
            'rejection_reason', 'created_at',
        )

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.username if obj.reviewed_by_id else None

    def validate_wallet_address(self, v):
        if not re.fullmatch(r'0x[a-fA-F0-9]{40}', v):
            raise serializers.ValidationError('Enter a valid wallet address (0x + 40 hex characters).')
        return v

    def validate_serial_number(self, v):
        # duplicate protection: a serial can be resubmitted only if it was rejected
        if (
            CCURequest.objects.filter(serial_number__iexact=v)
            .exclude(status='rejected')
            .exists()
        ):
            raise serializers.ValidationError('This CCU serial number has already been submitted.')
        return v

    def validate_quantity(self, v):
        if v < 1:
            raise serializers.ValidationError('Number of CCUs must be at least 1.')
        return v


class RetirementSerializer(serializers.ModelSerializer):
    # read‑only fields exposed via API
    contract_address = serializers.SerializerMethodField(read_only=True)
    tx_status = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Retirement
        fields = (
            'id',
            'amount',
            'equivalent_ccu',
            'tx_hash',
            'contract_address',
            'tx_status',
            'reason',
            'reason_document',
            'note',
            'created_at',
        )
        read_only_fields = ('id', 'created_at', 'contract_address')

    def validate_tx_hash(self, v):
        v = (v or '').strip()
        if not re.fullmatch(r'0x[a-fA-F0-9]{64}', v):
            raise serializers.ValidationError('A valid Polygon transaction hash (0x + 64 hex chars) is required.')
        if Retirement.objects.filter(tx_hash__iexact=v).exists():
            raise serializers.ValidationError('This burn transaction hash has already been recorded.')
        from .chain import verify_burn_tx
        tx_status, err = verify_burn_tx(v)
        if tx_status == 'Failed':
            raise serializers.ValidationError(err)
        return v

    # ------------------------------------------------------------------
    # Existing validator (unchanged)
    # ------------------------------------------------------------------
    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError('Amount must be greater than zero.')
        return v

    # ------------------------------------------------------------------
    # Method that supplies the constant contract address
    # ------------------------------------------------------------------
    def get_contract_address(self, obj):
        """Return the BCOX contract address that the front‑end already knows."""
        from .chain import BCOX_CONTRACT
        return BCOX_CONTRACT

    # ------------------------------------------------------------------
    # Method that resolves on‑chain transaction status
    # ------------------------------------------------------------------
    def get_tx_status(self, obj):
        """Return a simple status string for the transaction."""
        if not obj.tx_hash:
            return None
        try:
            from django.conf import settings
            from web3 import Web3
            w3 = Web3(
                Web3.HTTPProvider(
                    getattr(settings, 'POLYGON_AMOY_RPC',
                            'https://rpc-amoy.polygon.technology')
                )
            )
            receipt = w3.eth.get_transaction_receipt(obj.tx_hash)
            return 'Success' if receipt.status == 1 else 'Failed'
        except Exception:
            return 'Pending'