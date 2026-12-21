from web3 import Web3

RPC = 'https://polygon-amoy-bor-rpc.publicnode.com'   # change if this one is down
CONTRACT = '0x20FFBDA000DB56b3EA71EeB5B976c1E111E498d9'
CANDIDATE = '0x54eBB614943291EBEFb025B28F14c013eAD7d4D7'   # wallet to test (public address only)
RECEIVER = CANDIDATE

ABI = [{
    "name": "depositCCU", "type": "function", "stateMutability": "nonpayable", "outputs": [],
    "inputs": [
        {"name": "to", "type": "address"},
        {"name": "serialNumber", "type": "string"},
        {"name": "standard", "type": "string"},
        {"name": "projectId", "type": "string"},
        {"name": "vintageYear", "type": "string"},
        {"name": "amount", "type": "uint256"},
    ],
}]

w3 = Web3(Web3.HTTPProvider(RPC))
c = w3.eth.contract(address=Web3.to_checksum_address(CONTRACT), abi=ABI)
try:
    # eth_call only SIMULATES the transaction: nothing is sent, nothing is spent, no key needed
    c.functions.depositCCU(Web3.to_checksum_address(RECEIVER), 'TEST-SIM-001', 'Verra VCS',
                           'PRJ-SIM', '2024', 1).call({'from': Web3.to_checksum_address(CANDIDATE)})
    print('ALLOWED: this wallet can call depositCCU')
except Exception as e:
    print('NOT ALLOWED or reverted:', e)