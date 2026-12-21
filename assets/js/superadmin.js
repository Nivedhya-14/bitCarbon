(function () {
  const me = Auth.guard('superadmin');
  if (!me) return;

  const $ = id => document.getElementById(id);
  const fmt = t => t ? new Date(t).toLocaleString() : '—';
  const short = w => w ? w.slice(0, 6) + '…' + w.slice(-4) : '—';
  const qs = o => {
    const p = new URLSearchParams();
    Object.entries(o).forEach(([k, v]) => { if (v !== '' && v != null) p.set(k, v); });
    const s = p.toString(); return s ? '?' + s : '';
  };
  const roleTag = r => `<span class="tag role-${esc(r)}">${esc(r)}</span>`;
  const actTag = a => `<span class="tag act act-${esc(a)}">${esc(a.replace(/_/g, ' '))}</span>`;
  const statusTag = s => `<span class="tag ${esc(s)}">${esc(s)}</span>`;
  const ACTIONS = ['login', 'login_failed', 'logout', 'register', 'ccu_submit', 'ccu_approve', 'ccu_reject',
                   'retire', 'user_create', 'user_update', 'user_delete', 'password_reset'];
  const ROLES = ['superadmin', 'administrator', 'partner', 'user'];
  const roleOptions = sel => ROLES.map(r => `<option value="${r}"${r === sel ? ' selected' : ''}>${r}</option>`).join('');
  const msg = (el, text, ok) => { el.textContent = text; el.className = 'msg ' + (ok ? 'ok' : 'bad'); };
  const debounce = (fn, ms = 300) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  let tab = 'overview', reviewer = '', reviewerName = '', liveTimer = null;

  $('who').textContent = 'Logged in as: ' + me.username + ' (superadmin)';
  $('logout').onclick = () => Auth.logout();
  $('aa').innerHTML += ACTIONS.map(a => `<option value="${a}">${a.replace(/_/g, ' ')}</option>`).join('');

  const fail = (tbody, cols, e) => { tbody.innerHTML = `<tr><td colspan="${cols}">${esc(e.message)}</td></tr>`; };

  /* ---------------- tabs ---------------- */
  const loaders = { overview: loadOverview, users: loadUsers, verifiers: loadVerifiers,
                    requests: loadRequests, retirements: loadRetirements, audit: loadAudit };

  function show(t) {
    tab = t;
    document.querySelectorAll('#nav button').forEach(b => b.classList.toggle('on', b.dataset.t === t));
    Object.keys(loaders).forEach(k => $('t-' + k).classList.toggle('hide', k !== t));
    if (t !== 'audit') { $('aLive').checked = false; stopLive(); }
    loaders[t]();
  }
  $('nav').addEventListener('click', e => {
    const b = e.target.closest('button[data-t]');
    if (b) show(b.dataset.t);
  });

  /* ---------------- overview ---------------- */
  async function loadOverview() {
    try {
      const o = await api('/superadmin/overview/');
      const card = (label, val, sub) =>
        `<div class="stat"><span>${label}</span><b>${esc(val)}</b><span>${sub || ''}</span></div>`;
      $('ovUsers').innerHTML =
        card('Total accounts', o.users_total, o.inactive + ' disabled') +
        card('Superadmins', o.roles.superadmin) + card('Administrators', o.roles.administrator) +
        card('Partners', o.roles.partner) + card('Users', o.roles.user);
      $('ovStats').innerHTML =
        card('Pending CCUs', o.requests.pending, 'awaiting review') +
        card('Approved CCUs', o.requests.approved) + card('Rejected CCUs', o.requests.rejected) +
        card('Total deposited', o.total_deposited, 'BCOX minted') +
        card('Total retired', o.total_retired, 'BCOX burned') +
        card('Circulating', o.circulating, 'BCOX live');
      $('ovRecent').innerHTML = o.recent.length ? o.recent.map(a =>
        `<li><span>${actTag(a.action)} <b>${esc(a.actor || 'unknown')}</b> <small>${esc(a.detail)}</small></span>
         <small>${fmt(a.time)}</small></li>`).join('') : '<li>No activity yet.</li>';
    } catch (e) { $('ovRecent').innerHTML = '<li>' + esc(e.message) + '</li>'; }
  }
  $('ovMore').onclick = () => show('audit');

  /* ---------------- users ---------------- */
  async function loadUsers() {
    try {
      const rows = await api('/superadmin/users/' + qs({ q: $('uq').value.trim(), role: $('ur').value }));
      $('uRows').innerHTML = rows.length ? rows.map(u => `<tr>
        <td>${u.id}</td><td><b>${esc(u.username)}</b></td><td>${esc(u.email) || '—'}</td><td>${roleTag(u.role)}</td>
        <td title="${esc(u.wallet)}">${esc(short(u.wallet))}</td>
        <td><span class="tag ${u.is_active ? 'on' : 'off'}">${u.is_active ? 'active' : 'disabled'}</span></td>
        <td>${esc(u.balance)}</td><td>${u.requests}</td><td>${fmt(u.joined)}</td><td>${fmt(u.last_login)}</td>
        <td><button class="btn2 sm" data-view="${u.id}">View</button></td></tr>`).join('')
        : '<tr><td colspan="11">No users found.</td></tr>';
    } catch (e) { fail($('uRows'), 11, e); }
  }
  $('uq').addEventListener('input', debounce(loadUsers));
  $('ur').addEventListener('change', loadUsers);
  $('uRows').addEventListener('click', e => {
    const b = e.target.closest('button[data-view]');
    if (b) openUser(+b.dataset.view);
  });

  /* ---------------- modal ---------------- */
  const openModal = html => { $('mbody').innerHTML = html; $('modal').classList.remove('hide'); };
  const closeModal = () => $('modal').classList.add('hide');
  $('mx').onclick = closeModal;
  $('modal').addEventListener('mousedown', e => { if (e.target === $('modal')) closeModal(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

  $('uAdd').onclick = () => {
    openModal(`<h2>Add user</h2>
      <form id="addForm">
        <div class="row"><div><label>Username</label><input name="username" required minlength="3" maxlength="30"></div>
          <div><label>Role</label><select name="role">${roleOptions('user')}</select></div></div>
        <div class="row"><div><label>Email (optional)</label><input name="email" type="email"></div>
          <div><label>Wallet (optional)</label><input name="wallet" placeholder="0x..."></div></div>
        <label>Password</label><input name="password" type="password" required minlength="8" autocomplete="new-password">
        <p class="msg" id="addMsg"></p>
        <button class="btn2" type="submit">Create user</button>
      </form>`);
    $('addForm').addEventListener('submit', async e => {
      e.preventDefault();
      try {
        await api('/superadmin/users/', { method: 'POST', body: JSON.stringify(Object.fromEntries(new FormData(e.target))) });
        closeModal(); loadUsers();
      } catch (x) { msg($('addMsg'), x.message, false); }
    });
  };

  async function openUser(id) {
    let d;
    try { d = await api('/superadmin/users/' + id + '/'); } catch (e) { alert(e.message); return; }
    const self = d.username === me.username;
    openModal(`
      <h2>${esc(d.username)} ${roleTag(d.role)}
        <span class="tag ${d.is_active ? 'on' : 'off'}">${d.is_active ? 'active' : 'disabled'}</span></h2>
      <p class="mini">ID ${d.id} · joined ${fmt(d.joined)} · last login ${fmt(d.last_login)}</p>
      <div class="stats s3">
        <div class="stat"><span>BCOX balance</span><b>${esc(d.balance)}</b></div>
        <div class="stat"><span>Deposited</span><b>${esc(d.deposited)}</b></div>
        <div class="stat"><span>Retired</span><b>${esc(d.retired)}</b></div>
      </div>

      <h3>Account details</h3>
      <form id="editForm">
        <div class="row">
          <div><label>Role</label><select name="role" ${self ? 'disabled' : ''}>${roleOptions(d.role)}</select></div>
          <div><label>Status</label><select name="is_active" ${self ? 'disabled' : ''}>
            <option value="true"${d.is_active ? ' selected' : ''}>Active</option>
            <option value="false"${d.is_active ? '' : ' selected'}>Disabled</option></select></div>
        </div>
        <div class="row">
          <div><label>Email</label><input name="email" type="email" value="${esc(d.email)}"></div>
          <div><label>Wallet address</label><input name="wallet" value="${esc(d.wallet)}"></div>
        </div>
        ${self ? '<p class="mini">You cannot change your own role or status.</p>' : ''}
        <p class="msg" id="editMsg"></p>
        <button class="btn2" type="submit">Save changes</button>
      </form>

      <h3>Reset password</h3>
      <div class="inline"><input id="newPw" type="password" placeholder="New password" autocomplete="new-password">
        <button class="btn2" id="pwBtn">Set new password</button></div>
      <p class="msg" id="pwMsg"></p>

      <h3>CCU requests (${d.requests.length})</h3>
      <div class="scroll"><table><thead><tr><th>Serial</th><th>Standard</th><th>CCUs</th><th>Status</th><th>Verified by</th><th>Submitted</th></tr></thead><tbody>
        ${d.requests.length ? d.requests.map(r => `<tr><td>${esc(r.serial_number)}</td><td>${esc(r.standard_label)}</td>
          <td>${esc(r.quantity)}</td><td>${statusTag(r.status)}</td><td>${esc(r.reviewed_by_name) || '—'}</td>
          <td>${fmt(r.created_at)}</td></tr>`).join('') : '<tr><td colspan="6">None.</td></tr>'}
      </tbody></table></div>

      <h3>Retirements (${d.retirements.length})</h3>
      <div class="scroll"><table><thead><tr><th>Amount</th><th>Note</th><th>Time</th></tr></thead><tbody>
        ${d.retirements.length ? d.retirements.map(r => `<tr><td>${esc(r.amount)}</td><td>${esc(r.note)}</td>
          <td>${fmt(r.time)}</td></tr>`).join('') : '<tr><td colspan="3">None.</td></tr>'}
      </tbody></table></div>

      <h3>Recent activity</h3>
      <ul class="feed">${d.activity.length ? d.activity.map(a =>
        `<li><span>${actTag(a.action)} <small>${esc(a.detail)}</small></span><small>${fmt(a.time)}</small></li>`).join('')
        : '<li>No activity.</li>'}</ul>

      ${self ? '' : `<div class="danger"><b>Danger zone</b>
        <p class="mini">Deleting removes this account together with all their CCU requests and retirements. To block access but keep the records, set Status to Disabled instead.</p>
        <button class="btn2 red" id="delBtn">Delete this user</button></div>`}`);

    $('editForm').addEventListener('submit', async e => {
      e.preventDefault();
      const f = e.target.elements, body = { email: f.email.value.trim(), wallet: f.wallet.value.trim() };
      if (!self) { body.role = f.role.value; body.is_active = f.is_active.value === 'true'; }
      try {
        await api('/superadmin/users/' + id + '/', { method: 'PATCH', body: JSON.stringify(body) });
        msg($('editMsg'), 'Saved.', true); loadUsers();
      } catch (x) { msg($('editMsg'), x.message, false); }
    });
    $('pwBtn').onclick = async () => {
      try {
        const r = await api('/superadmin/users/' + id + '/password/', { method: 'POST', body: JSON.stringify({ password: $('newPw').value }) });
        $('newPw').value = ''; msg($('pwMsg'), r.detail, true);
      } catch (x) { msg($('pwMsg'), x.message, false); }
    };
    if (!self) $('delBtn').onclick = async () => {
      if (!confirm(`Delete ${d.username} and all their records? This cannot be undone.`)) return;
      try { await api('/superadmin/users/' + id + '/', { method: 'DELETE' }); closeModal(); loadUsers(); }
      catch (x) { alert(x.message); }
    };
  }

  /* ---------------- verifiers ---------------- */
  async function loadVerifiers() {
    try {
      const rows = await api('/superadmin/verifiers/');
      $('vRows').innerHTML = rows.length ? rows.map(v => `<tr>
        <td><b>${esc(v.username)}</b></td><td>${roleTag(v.role)}</td>
        <td><span class="tag ${v.is_active ? 'on' : 'off'}">${v.is_active ? 'active' : 'disabled'}</span></td>
        <td>${v.approved}</td><td>${v.rejected}</td><td>${esc(v.ccus_approved)}</td><td>${fmt(v.last_review)}</td>
        <td><button class="btn2 sm" data-rv="${v.id}" data-name="${esc(v.username)}">View their verifications</button></td></tr>`).join('')
        : '<tr><td colspan="8">No verifiers.</td></tr>';
    } catch (e) { fail($('vRows'), 8, e); }
  }
  $('vRows').addEventListener('click', e => {
    const b = e.target.closest('button[data-rv]');
    if (!b) return;
    reviewer = b.dataset.rv; reviewerName = b.dataset.name; $('rs').value = ''; $('rq').value = '';
    show('requests');
  });

  /* ---------------- requests ---------------- */
  async function loadRequests() {
    $('rchip').classList.toggle('hide', !reviewer);
    $('rchip').innerHTML = reviewer ? `Verified by: <b>${esc(reviewerName)}</b> <button class="link" id="rClear">✕</button>` : '';
    try {
      const rows = await api('/superadmin/requests/' + qs({ status: $('rs').value, q: $('rq').value.trim(), reviewer }));
      $('rRows').innerHTML = rows.length ? rows.map(r => `<tr>
        <td>${r.id}</td><td>${esc(r.username)}</td><td>${esc(r.serial_number)}</td><td>${esc(r.standard_label)}</td>
        <td>${esc(r.project_id)}</td><td>${esc(r.vintage_year)}</td><td>${esc(r.quantity)}</td>
        <td>${statusTag(r.status)}${r.rejection_reason ? `<div class="mini">${esc(r.rejection_reason)}</div>` : ''}</td>
        <td>${esc(r.reviewed_by_name) || '—'}</td><td>${fmt(r.reviewed_at)}</td><td>${fmt(r.created_at)}</td>
        <td>${r.status === 'pending'
          ? `<button class="btn2 sm" data-a="approve" data-id="${r.id}">Approve</button>
             <button class="btn2 sm red" data-a="reject" data-id="${r.id}">Reject</button>` : '—'}</td></tr>`).join('')
        : '<tr><td colspan="12">Nothing here.</td></tr>';
    } catch (e) { fail($('rRows'), 12, e); }
  }
  $('rq').addEventListener('input', debounce(loadRequests));
  $('rs').addEventListener('change', loadRequests);
  $('rchip').addEventListener('click', e => {
    if (e.target.id === 'rClear') { reviewer = ''; reviewerName = ''; loadRequests(); }
  });
  $('rRows').addEventListener('click', async e => {
    const b = e.target.closest('button[data-a]');
    if (!b) return;
    let reason = '';
    if (b.dataset.a === 'reject') reason = prompt('Reason for rejection (optional):') || '';
    else if (!confirm('Approve this CCU and mint BCOX?')) return;
    try {
      await api(`/admin/requests/${b.dataset.id}/${b.dataset.a}/`, { method: 'POST', body: JSON.stringify({ reason }) });
      loadRequests();
    } catch (x) { alert(x.message); }
  });

  /* ---------------- retirements ---------------- */
  async function loadRetirements() {
    try {
      const rows = await api('/superadmin/retirements/');
      $('tRows').innerHTML = rows.length ? rows.map(r => `<tr><td>${r.id}</td><td>${esc(r.user)}</td>
        <td>${esc(r.amount)}</td><td>${esc(r.note)}</td><td>${fmt(r.time)}</td></tr>`).join('')
        : '<tr><td colspan="5">No retirements yet.</td></tr>';
    } catch (e) { fail($('tRows'), 5, e); }
  }

  /* ---------------- activity log ---------------- */
  async function loadAudit() {
    try {
      const rows = await api('/superadmin/audit/' + qs({ q: $('aq').value.trim(), action: $('aa').value, limit: $('al').value }));
      $('aRows').innerHTML = rows.length ? rows.map(a => `<tr>
        <td>${fmt(a.time)}</td><td><b>${esc(a.actor || 'unknown')}</b></td><td>${a.role ? roleTag(a.role) : '—'}</td>
        <td>${actTag(a.action)}</td><td>${esc(a.detail)}</td><td>${esc(a.ip) || '—'}</td></tr>`).join('')
        : '<tr><td colspan="6">No activity found.</td></tr>';
    } catch (e) { fail($('aRows'), 6, e); }
  }
  const stopLive = () => { clearInterval(liveTimer); liveTimer = null; };
  $('aLive').addEventListener('change', e => {
    stopLive();
    if (e.target.checked) liveTimer = setInterval(loadAudit, 10000);
  });
  $('aRef').onclick = loadAudit;
  $('aq').addEventListener('input', debounce(loadAudit));
  $('aa').addEventListener('change', loadAudit);
  $('al').addEventListener('change', loadAudit);

  show('overview');
})();
