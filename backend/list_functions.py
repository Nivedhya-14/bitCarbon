from web3 import Web3

RPC = 'https://polygon-amoy-bor-rpc.publicnode.com'   # change if this one is down
CONTRACT = '0x61dd23864b16ea458fc69785407c15f73b0d1496'

CANDIDATES = [
    # standard token
    'name()', 'symbol()', 'decimals()', 'totalSupply()', 'balanceOf(address)', 'transfer(address,uint256)',
    'transferFrom(address,address,uint256)', 'approve(address,uint256)', 'allowance(address,address)',
    'increaseAllowance(address,uint256)', 'decreaseAllowance(address,uint256)',
    # owner / roles
    'owner()', 'transferOwnership(address)', 'renounceOwnership()', 'pause()', 'unpause()', 'paused()',
    'hasRole(bytes32,address)', 'grantRole(bytes32,address)', 'revokeRole(bytes32,address)',
    'renounceRole(bytes32,address)', 'getRoleAdmin(bytes32)', 'DEFAULT_ADMIN_ROLE()', 'VERIFIER_ROLE()',
    'supportsInterface(bytes4)',
    # verifier management (the contract's own wording is "verifier")
    'addVerifier(address)', 'removeVerifier(address)', 'isVerifier(address)', 'verifiers(address)',
    'setVerifier(address,bool)', 'grantVerifier(address)', 'revokeVerifier(address)', 'registerVerifier(address)',
    'deleteVerifier(address)', 'addVerifiers(address[])', 'authorizeVerifier(address)', 'updateVerifier(address,bool)',
    'verifierCount()', 'getVerifiers()', 'verifier(address)', 'isAuthorizedVerifier(address)',
    'setVerifierStatus(address,bool)', 'whitelistVerifier(address)',
    # carbon credit functions
    'depositCCU(address,string,string,string,string,uint256)',
    'retire(uint256)', 'retire(uint256,string)', 'retireCCU(uint256)', 'retireCCU(uint256,string)',
    'retireTokens(uint256)', 'retireTokens(uint256,string)', 'retireBCOX(uint256)', 'retireBCOX(uint256,string)',
    'burn(uint256)', 'burnFrom(address,uint256)', 'totalRetired()', 'totalDeposited()', 'totalCCUDeposited()',
    'isSerialUsed(string)', 'serialUsed(string)', 'usedSerials(string)', 'isCCUUsed(string)', 'ccuUsed(string)',
    'isSerialRegistered(string)', 'getCCU(string)', 'getCCUDetails(string)', 'ccuRecords(string)', 'ccus(string)',
    'retirements(uint256)', 'retirementCount()', 'getRetirement(uint256)', 'retiredBy(address)', 'retiredOf(address)',
    'maxSupply()', 'cap()', 'circulatingSupply()', 'totalRetiredBy(address)', 'retiredBalance(address)',
]

by_selector = {bytes(Web3.keccak(text=s))[:4].hex(): s for s in CANDIDATES}


def selectors_in(code):
    """Function selectors the contract's dispatcher checks: PUSH4 <selector> followed by EQ / GT / LT."""
    found = set()
    for i in range(len(code) - 5):
        if code[i] == 0x63 and code[i + 5] in (0x14, 0x11, 0x10):
            found.add(code[i + 1:i + 5].hex())
    return found


if __name__ == '__main__':
    w3 = Web3(Web3.HTTPProvider(RPC))
    code = bytes(w3.eth.get_code(Web3.to_checksum_address(CONTRACT)))
    print('Contract code size:', len(code), 'bytes')
    print('Functions found in the contract:')
    for sel in sorted(selectors_in(code), key=lambda s: by_selector.get(s, 'zzz' + s)):
        print('  0x' + sel, by_selector.get(sel, '(name not recognised)'))