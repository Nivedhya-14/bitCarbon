(function () {
  const me = Auth.guard('user');
  if (!me) return;

  const $ = id => document.getElementById(id);
  const show = (el, text, ok) => { el.textContent = text; el.className = 'msg ' + (ok ? 'ok' : 'bad'); };

  $('who').textContent = me.username;
  $('logout').onclick = () => Auth.logout();
  if (me.wallet) document.querySelector('[name=wallet_address]').value = me.wallet;

  // 1. Live update: Equivalent CCU changes automatically as user types BCOX amount
  const retAmount = $('retAmount');
  const retEquiv = $('retEquiv');
  if (retAmount && retEquiv) {
    retAmount.addEventListener('input', () => {
      const val = parseFloat(retAmount.value) || 0;
      retEquiv.value = val > 0 ? `${val} CCU (${val} Metric Tons CO₂)` : '';
    });
  }

  // 2. Load Stats & Activity Feed
  async function load() {
    try {
      const s = await api('/stats/');
      $('sBal').textContent = Number(s.balance).toLocaleString() + ' BCOX';
      $('sDep').textContent = Number(s.total_deposited).toLocaleString() + ' BCOX';
      $('sRet').textContent = Number(s.total_retired).toLocaleString() + ' BCOX';
      $('sCirc').textContent = Number(s.circulating).toLocaleString() + ' BCOX';

      const feed = await api('/activity/');
      $('feed').innerHTML = feed.length ? feed.map(i => `
        <li><span>${i.type === 'deposit' ? 'CCU deposit' : 'Retired'} · ${esc(i.amount)}
          <small>${esc(i.ref)}</small></span>
          <span><small>${esc(i.status)} · ${new Date(i.time).toLocaleString()}</small></span></li>`).join('')
        : '<li>No activity yet.</li>';
    } catch (e) {
      $('feed').innerHTML = '<li>' + esc(e.message) + '</li>';
    }
  }

  // 3. CCU Deposit Request Form Submission
  $('ccuForm').addEventListener('submit', async e => {
    e.preventDefault();
    const f = e.target, m = $('ccuMsg');
    try {
      await api('/requests/', { method: 'POST', body: JSON.stringify(Object.fromEntries(new FormData(f))) });
      show(m, 'Submitted. An admin will verify it within 24–48 hours.', true);
      f.reset(); load();
    } catch (x) { show(m, x.message, false); }
  });

  // 4. On-Chain Retire & Burn Form Submission (MetaMask + Django + Polygonscan link)
  $('retForm').addEventListener('submit', async e => {
    e.preventDefault();
    const f = e.target, m = $('retMsg');
    if (!confirm('Retiring BCOX will permanently burn tokens on the Polygon blockchain. Continue?')) return;

    try {
      show(m, '⏳ Please confirm the burn transaction in your MetaMask wallet...', true);

      // Step A: Trigger on-chain burn() in MetaMask
      const txHash = await Wallet.burn(f.amount.value);
      show(m, '⏳ Transaction submitted! Recording in ESG audit ledger...', true);

      // Step B: Prepare form data with on-chain tx_hash
      const formData = new FormData(f);
      formData.set('equivalent_ccu', f.amount.value);
      formData.set('tx_hash', txHash);

      const fileInput = f.querySelector('input[type="file"]');
      if (fileInput && !fileInput.files.length) {
        formData.delete('reason_document');
      }

      // Step C: Save record to Django Backend
      const auth = Auth.get();
      const res = await fetch(API + '/retire/', {
        method: 'POST',
        headers: {
          'Authorization': 'Token ' + auth.token
        },
        body: formData
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || Object.values(data).flat().join(' ') || 'Retirement record failed.');
      }

      // Step D: Show clickable links to Polygonscan & Contract Address
      const contractAddr = data.contract_address || '0x20FFBDA000DB56b3EA71EeB5B976c1E111E498d9';
      const newBal = data.balance !== undefined ? Number(data.balance).toLocaleString() : '—';
      m.innerHTML = `✅ <b>Burned Successfully on Polygon!</b><br>
        <a href="https://amoy.polygonscan.com/tx/${txHash}" target="_blank" style="color:#2e9e5b;font-weight:600;text-decoration:underline;">
          📄 View Transaction on Polygonscan ↗
        </a><br>
        <a href="https://amoy.polygonscan.com/address/${contractAddr}" target="_blank" style="color:#2e9e5b;font-weight:600;text-decoration:underline;">
          🔗 Contract Address: ${contractAddr.slice(0,8)}...${contractAddr.slice(-6)} ↗
        </a><br>
        <span style="color:#555;font-size:0.9em;">New BCOX Balance: <b>${newBal} BCOX</b></span>`;
      m.className = 'msg ok';

      f.reset();
      if (retEquiv) retEquiv.value = '';
      load();
    } catch (x) {
      if (x.code === 4001) {
        show(m, '❌ Transaction rejected in MetaMask.', false);
      } else {
        show(m, '❌ ' + (x.message || x), false);
      }
    }
  });

  load();
})();
