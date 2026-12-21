// ===== Settings: Polygon Amoy & BitCarbon (BCOX) Contract =====
const BCOX = {
  contract: '0x20FFBDA000DB56b3EA71EeB5B976c1E111E498d9',
  symbol: 'BCOX',
  decimals: 18,
  chainId: '0x13882', // 80002 in hex = Polygon Amoy testnet
  chain: {
    chainId: '0x13882',
    chainName: 'Polygon Amoy Testnet',
    nativeCurrency: { name: 'POL', symbol: 'POL', decimals: 18 },
    rpcUrls: ['https://rpc-amoy.polygon.technology'],
    blockExplorerUrls: ['https://amoy.polygonscan.com']
  }
};

// Helper: Convert decimal amount to 18-decimal BigInt (e.g., "10" -> 10000000000000000000n)
function toWei(amount, decimals = 18) {
  const parts = amount.toString().split('.');
  const whole = parts[0] || '0';
  const fraction = (parts[1] || '').slice(0, decimals).padEnd(decimals, '0');
  return BigInt(whole + fraction);
}

const Wallet = {
  installed() { 
    return typeof window.ethereum !== 'undefined'; 
  },

  // 1. Connect MetaMask (0 POL required)
  async connect() {
    if (!this.installed()) throw new Error('MetaMask is not installed. Get it at metamask.io');
    const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
    return accounts[0];
  },

  // 2. Ensure network is Polygon Amoy (0 POL required)
  async ensureNetwork() {
    try {
      await window.ethereum.request({ method: 'wallet_switchEthereumChain', params: [{ chainId: BCOX.chainId }] });
    } catch (e) {
      const code = e.code || (e.data && e.data.originalError && e.data.originalError.code);
      if (code !== 4902) throw e; // 4902 = Network not added yet
      await window.ethereum.request({ method: 'wallet_addEthereumChain', params: [BCOX.chain] });
    }
  },

  // 3. User links wallet to Django account via gasless signature (0 POL required)
  async link(address) {
    if (typeof api === 'undefined') return address; // Fallback if auth.js api is not present
    const { message } = await api('/auth/wallet/nonce/', { method: 'POST', body: JSON.stringify({ address }) });
    const hex = '0x' + Array.from(new TextEncoder().encode(message))
      .map(b => b.toString(16).padStart(2, '0')).join('');
    const signature = await window.ethereum.request({ method: 'personal_sign', params: [hex, address] });
    const res = await api('/auth/wallet/link/', { method: 'POST', body: JSON.stringify({ address, signature }) });
    if (typeof Auth !== 'undefined') {
      const a = Auth.get(); 
      if (a) { a.wallet = res.wallet; Auth.save(a); }
    }
    return res.wallet;
  },

  // 4. Read real on-chain BCOX balance (0 POL required)
  async balance(address) {
    const cleanAddr = address.toLowerCase().replace('0x', '').padStart(64, '0');
    // 0x70a08231 is balanceOf(address)
    const data = '0x70a08231' + cleanAddr;
    const hex = await window.ethereum.request({ method: 'eth_call', params: [{ to: BCOX.contract, data }, 'latest'] });
    if (!hex || hex === '0x') return 0;
    return Number(BigInt(hex) * 10000n / 10n ** BigInt(BCOX.decimals)) / 10000;
  },

  // 5. Add BCOX token to MetaMask view (0 POL required)
  async watchToken() {
    return window.ethereum.request({
      method: 'wallet_watchAsset',
      params: { 
        type: 'ERC20', 
        options: { 
          address: BCOX.contract, 
          symbol: BCOX.symbol, 
          decimals: BCOX.decimals 
        } 
      }
    });
  },

  // Helper: Send contract transaction with dynamic Polygon Amoy gas fees
  async _sendContractTx(from, callData) {
    const tx = { from, to: BCOX.contract, data: callData };
    try {
      const [gasPriceHex, priorityHex] = await Promise.all([
        window.ethereum.request({ method: 'eth_gasPrice' }),
        window.ethereum.request({ method: 'eth_maxPriorityFeePerGas' }).catch(() => null)
      ]);
      const minPriority = 30_000_000_000n; // 30 Gwei (above Polygon Amoy's 25 Gwei minimum)
      const netPriority = priorityHex ? (BigInt(priorityHex) * 120n) / 100n : 0n;
      const maxPriorityFeePerGas = netPriority > minPriority ? netPriority : minPriority;

      const netGasPrice = gasPriceHex ? (BigInt(gasPriceHex) * 125n) / 100n : 0n;
      const maxFeePerGas = netGasPrice + maxPriorityFeePerGas;

      tx.maxPriorityFeePerGas = '0x' + maxPriorityFeePerGas.toString(16);
      tx.maxFeePerGas = '0x' + maxFeePerGas.toString(16);
    } catch (_) {
      // Fall back to MetaMask's automatic gas estimation if RPC fee queries fail
    }

    return window.ethereum.request({
      method: 'eth_sendTransaction',
      params: [tx]
    });
  },

  // 6. ON-CHAIN MINT (Used by Admin with gas)
  async mint(toAddress, ccuAmount) {
    await this.ensureNetwork();
    const adminAccounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
    const admin = adminAccounts[0];

    // Encode mint(address to, uint256 amount) -> selector 0x40c10f19
    const cleanTo = toAddress.toLowerCase().replace('0x', '').padStart(64, '0');
    const weiAmount = toWei(ccuAmount, BCOX.decimals);
    const amountHex = weiAmount.toString(16).padStart(64, '0');
    const callData = '0x40c10f19' + cleanTo + amountHex;

    return this._sendContractTx(admin, callData);
  },

  // 7. ON-CHAIN BURN (Calls smart contract burn(uint256) function on Polygon)
  async burn(amount) {
    await this.ensureNetwork();
    const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
    const user = accounts[0];

    // Method selector for burn(uint256) -> 0x42966c68 (matches Button #2 on your contract)
    const weiAmount = toWei(amount, BCOX.decimals);
    const amountHex = weiAmount.toString(16).padStart(64, '0');
    const callData = '0x42966c68' + amountHex;

    return this._sendContractTx(user, callData); // Returns on-chain TxHash (e.g. 0xabc123...)
  }
};

// ===== Wires buttons on user.html =====
(function () {
  const $ = id => document.getElementById(id);
  if (!$('wConnect')) return;

  const say = (t, ok) => { 
    if ($('wMsg')) {
      $('wMsg').textContent = t; 
      $('wMsg').className = 'msg ' + (ok ? 'ok' : 'bad'); 
    }
  };
  const fail = e => say(e.code === 4001 ? 'You rejected the request in MetaMask.' : (e.message || e), false);

  function showStatus() {
    const a = typeof Auth !== 'undefined' ? Auth.get() : null;
    const addr = a && a.wallet ? a.wallet : null;
    if ($('wStatus')) {
      $('wStatus').textContent = addr ? 'Linked wallet: ' + addr : 'No wallet linked yet.';
    }
    const field = document.querySelector('[name=wallet_address]');
    if (field && addr) field.value = addr;
  }

  async function refreshBalance() {
    let addr = null;
    if (typeof Auth !== 'undefined') {
      const a = Auth.get();
      if (a && a.wallet) addr = a.wallet;
    }
    if (!addr && window.ethereum && window.ethereum.selectedAddress) {
      addr = window.ethereum.selectedAddress;
    }
    if (!addr || !Wallet.installed()) return;

    try {
      const bal = await Wallet.balance(addr);
      if ($('wBal')) $('wBal').textContent = bal + ' BCOX';
      if ($('sBal')) $('sBal').textContent = bal.toLocaleString() + ' BCOX';
    } catch (e) {
      if ($('wBal')) $('wBal').textContent = '—';
    }
  }

  $('wConnect').onclick = async () => {
    try {
      const addr = await Wallet.connect();
      await Wallet.ensureNetwork();
      const linked = await Wallet.link(addr);
      const field = document.querySelector('[name=wallet_address]');
      if (field) field.value = linked;
      showStatus(); 
      await refreshBalance();
      say('Wallet connected successfully!', true);
    } catch (e) { fail(e); }
  };

  if ($('wAdd')) {
    $('wAdd').onclick = async () => {
      try { 
        await Wallet.ensureNetwork(); 
        await Wallet.watchToken(); 
        say('BCOX added to MetaMask token list.', true); 
      } catch (e) { fail(e); }
    };
  }

  if (Wallet.installed()) {
    window.ethereum.on('accountsChanged', () => location.reload());
    window.ethereum.on('chainChanged', () => location.reload());
  } else {
    say('MetaMask not detected. Install it to connect.', false);
  }

  showStatus(); 
  refreshBalance();
})();