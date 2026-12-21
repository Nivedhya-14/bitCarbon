(function () {
  const me = Auth.guard('admin');
  if (!me) return;

  const $ = id => document.getElementById(id);
  let status = 'pending';

  $('who').textContent = 'Logged in as: ' + me.username + ' (' + me.role + ')';
  $('logout').onclick = () => Auth.logout();

  async function load() {
    try {
      const s = await api('/admin/stats/');
      $('sP').textContent = s.pending; 
      $('sA').textContent = s.approved; 
      $('sR').textContent = s.rejected;

      const rows = await api('/admin/requests/?status=' + status);
      $('rows').innerHTML = rows.length ? rows.map(r => `
        <tr>
          <td>${esc(r.username)}</td>
          <td title="${esc(r.wallet_address)}">${esc(r.wallet_address.slice(0, 6))}…${esc(r.wallet_address.slice(-4))}</td>
          <td>${esc(r.serial_number)}</td>
          <td>${esc(r.standard_label)}</td>
          <td>${esc(r.project_id)}</td>
          <td>${esc(r.vintage_year)}</td>
          <td><b>${esc(r.quantity)} CCU</b></td>
          <td>${esc(r.notes || '—')}</td>
          <td>${new Date(r.created_at).toLocaleString()}</td>
          <td>${r.status === 'pending'
            ? `<button class="btn2 sm" data-a="approve" data-id="${r.id}" data-wallet="${esc(r.wallet_address)}" data-qty="${esc(r.quantity)}">Approve &amp; Mint</button>
               <button class="btn2 sm red" data-a="reject" data-id="${r.id}">Reject</button>`
            : `<span class="tag ${esc(r.status)}">${esc(r.status)}</span>`}</td>
        </tr>`).join('')
        : '<tr><td colspan="10">Nothing here.</td></tr>';
    } catch (e) {
      $('rows').innerHTML = '<tr><td colspan="10">' + esc(e.message) + '</td></tr>';
    }
  }

  $('tabs').addEventListener('click', e => {
    const b = e.target.closest('button[data-s]');
    if (!b) return;
    status = b.dataset.s;
    document.querySelectorAll('#tabs button').forEach(x => x.classList.toggle('on', x === b));
    load();
  });

  $('rows').addEventListener('click', async e => {
    const b = e.target.closest('button[data-a]');
    if (!b) return;

    const action = b.dataset.a;
    const reqId = b.dataset.id;

    // Handle Rejection
    if (action === 'reject') {
      const reason = prompt('Reason for rejection (optional):') || '';
      try {
        await api(`/admin/requests/${reqId}/reject/`, { method: 'POST', body: JSON.stringify({ reason }) });
        load();
      } catch (x) { alert(x.message); }
      return;
    }

    // Handle Approval & On-chain Minting
    if (action === 'approve') {
      const userWallet = b.dataset.wallet;
      const ccuQty = b.dataset.qty;

      if (!confirm(`Approve ${ccuQty} CCU and mint ${ccuQty} BCOX to ${userWallet} on Polygon Amoy?`)) {
        return;
      }

      const originalText = b.textContent;
      b.disabled = true;
      b.textContent = 'Minting on Amoy...';

      try {
        // 1. Verify Wallet helper is loaded
        if (typeof Wallet === 'undefined') {
          throw new Error('wallet.js is not loaded. Please add it to admin.html.');
        }

        // 2. Trigger on-chain mint in MetaMask (pays gas with Admin 1 POL)
        const txHash = await Wallet.mint(userWallet, ccuQty);
        console.log('Minted on-chain! Tx hash:', txHash);

        // 3. Inform the Django backend of approval and attach the Tx Hash
        await api(`/admin/requests/${reqId}/approve/`, {
          method: 'POST',
          body: JSON.stringify({ tx_hash: txHash })
        });

        alert(`✅ Success!\n${ccuQty} BCOX minted on Polygon Amoy.\n\nTx Hash: ${txHash}\nView on Polygonscan: https://amoy.polygonscan.com/tx/${txHash}`);
        load();

      } catch (err) {
        console.error('Approval/Mint failed:', err);
        const msg = err.code === 4001 
          ? 'Transaction was cancelled in MetaMask. Database not updated.' 
          : (err.message || err);
        alert('❌ Error: ' + msg);
        b.disabled = false;
        b.textContent = originalText;
      }
    }
  });

  load();
})();