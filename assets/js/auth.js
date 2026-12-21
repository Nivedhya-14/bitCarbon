// Change this when you deploy the backend
const API = 'http://127.0.0.1:8000/api';
const ADMIN_ROLES = ['superadmin', 'administrator', 'partner'];

const Auth = {
  save(d) { localStorage.setItem('bc_auth', JSON.stringify(d)); },
  get() { try { return JSON.parse(localStorage.getItem('bc_auth')); } catch (e) { return null; } },
  clear() { localStorage.removeItem('bc_auth'); },
  home(role) {
    if (role === 'superadmin') return 'superadmin.html';
    return ADMIN_ROLES.includes(role) ? 'admin.html' : 'user.html';
  },
  // page = 'superadmin', 'admin' or 'user'; sends the visitor to the right place if not allowed
  guard(page) {
    const a = this.get();
    if (!a) { location.replace('bcox.html'); return null; }
    const isAdmin = ADMIN_ROLES.includes(a.role);
    if ((page === 'superadmin' && a.role !== 'superadmin') ||
        (page === 'admin' && !isAdmin) ||
        (page === 'user' && isAdmin)) {
      location.replace(this.home(a.role)); return null;
    }
    return a;
  },
  async logout() {
    try { await api('/auth/logout/', { method: 'POST' }); } catch (e) {}
    this.clear(); location.replace('bcox.html');
  }
};

async function api(path, opts = {}) {
  const a = Auth.get();
  const headers = { 'Content-Type': 'application/json' };
  if (a && !path.startsWith('/auth/login')) headers.Authorization = 'Token ' + a.token;
  let res;
  try {
    res = await fetch(API + path, Object.assign({}, opts, { headers }));
  } catch (e) {
    throw new Error('Cannot reach the server. Is the Django backend running?');
  }
  if (res.status === 401) { Auth.clear(); location.replace('bcox.html'); throw new Error('Session expired'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || Object.values(data).flat().join(' ') || 'Request failed');
  }
  return data;
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
