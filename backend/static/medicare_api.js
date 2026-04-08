/* ============================================================
   MediCare Hub — medicare_api.js
   Shared library for admin.html
   ============================================================ */

/* ── STYLES ─────────────────────────────────────────────────
   Inject all CSS needed by admin portal
   ──────────────────────────────────────────────────────────── */
(function injectStyles(){
  const css = `
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --font:'Plus Jakarta Sans',sans-serif;
  --mono:'JetBrains Mono',monospace;
  --blue:#1a56db;--blue-lt:#e8f0fe;
  --teal:#0891b2;--teal-lt:#e0f7fa;
  --green:#15803d;--green-lt:#dcfce7;
  --red:#dc2626;--red-lt:#fee2e2;
  --amber:#b45309;--amber-lt:#fef3c7;
  --purple:#6d28d9;--purple-lt:#ede9fe;
  --navy:#0f172a;
  --text:#0d1b2a;--muted:#5a7184;--faint:#94a3b8;
  --border:#e2e8f0;
  --surface:#f7f9fc;--surface2:#f1f5f9;
  --r:8px;--r-lg:14px;
  --sh:0 2px 8px rgba(0,0,0,.08);
  --sh-lg:0 8px 30px rgba(0,0,0,.12);
}
body{font-family:var(--font);background:var(--surface);color:var(--text);font-size:13px;line-height:1.5}

/* ── SIDEBAR ── */
.sidebar{width:220px;min-height:100vh;background:var(--navy);display:flex;flex-direction:column;flex-shrink:0;position:sticky;top:0;height:100vh;overflow-y:auto}
.sb-logo{display:flex;align-items:center;gap:10px;padding:18px 16px 14px;border-bottom:1px solid rgba(255,255,255,.08)}
.sb-logo-icon{width:36px;height:36px;background:var(--blue);border-radius:9px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.sb-logo-icon svg{width:20px;height:20px}
.sb-logo-name{font-size:14px;font-weight:700;color:#fff;letter-spacing:-.3px}
.sb-logo-ver{font-size:10px;color:rgba(255,255,255,.4);margin-top:1px}
.sb-role{padding:10px 16px 4px;font-size:10px;font-weight:700;color:rgba(255,255,255,.3);text-transform:uppercase;letter-spacing:.08em}
.sb-nav{flex:1;padding:6px 10px}
.sb-sec{font-size:9px;font-weight:700;color:rgba(255,255,255,.25);text-transform:uppercase;letter-spacing:.1em;padding:10px 6px 4px;margin-top:4px}
.nav-item{display:flex;align-items:center;gap:9px;padding:8px 10px;border-radius:var(--r);cursor:pointer;color:rgba(255,255,255,.6);font-size:12px;font-weight:500;transition:all .15s;margin-bottom:1px;border:none;background:none;width:100%;text-align:left}
.nav-item:hover{background:rgba(255,255,255,.07);color:#fff}
.nav-item.active{background:rgba(26,86,219,.35);color:#fff;font-weight:700}
.nav-item svg{width:16px;height:16px;flex-shrink:0;opacity:.7}
.nav-item.active svg{opacity:1}
.sb-footer{padding:12px 10px;border-top:1px solid rgba(255,255,255,.08)}
.sb-user{display:flex;align-items:center;gap:8px}
.sb-av{width:32px;height:32px;border-radius:50%;background:var(--blue);display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#fff;flex-shrink:0}
.sb-uname{font-size:12px;font-weight:600;color:#fff;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sb-urole{font-size:10px;color:rgba(255,255,255,.4);text-transform:capitalize}
.sb-out{background:rgba(255,255,255,.08);border:none;border-radius:6px;padding:5px 8px;color:rgba(255,255,255,.5);font-size:11px;cursor:pointer;transition:all .15s;font-family:var(--font)}
.sb-out:hover{background:rgba(220,38,38,.3);color:#fff}

/* ── MAIN ── */
.main{flex:1;display:flex;flex-direction:column;min-width:0;overflow:hidden}
.topbar{display:flex;align-items:center;justify-content:space-between;padding:16px 24px;background:#fff;border-bottom:1px solid var(--border);position:sticky;top:0;z-index:50}
.tb-left h1{font-size:18px;font-weight:700;color:var(--text)}
.tb-left p{font-size:12px;color:var(--muted);margin-top:1px}
.tb-right{display:flex;align-items:center;gap:12px}
.notif-btn{position:relative;cursor:pointer;width:36px;height:36px;border-radius:50%;background:var(--surface2);display:flex;align-items:center;justify-content:center;transition:background .15s}
.notif-btn:hover{background:var(--blue-lt)}
.notif-btn svg{width:18px;height:18px;color:var(--muted)}
.ndot{position:absolute;top:6px;right:6px;width:8px;height:8px;border-radius:50%;background:var(--red);border:2px solid #fff;display:none}
.ndot.show{display:block}
.content{flex:1;padding:20px 24px;overflow-y:auto}

/* ── CARDS ── */
.card{background:#fff;border-radius:var(--r-lg);border:1px solid var(--border);box-shadow:var(--sh);margin-bottom:16px}
.card-head{display:flex;align-items:center;justify-content:space-between;padding:13px 16px;border-bottom:1px solid var(--border)}
.card-title{font-size:13px;font-weight:700;color:var(--text)}
.mb4{margin-bottom:16px}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.g2e{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:900px){.g2,.g2e{grid-template-columns:1fr}}

/* ── STATS ── */
.stat-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px}
@media(max-width:1000px){.stat-grid{grid-template-columns:repeat(2,1fr)}}
.stat-card{background:#fff;border-radius:var(--r-lg);padding:16px 18px;border:1px solid var(--border);box-shadow:var(--sh);cursor:default;transition:transform .15s,box-shadow .15s}
.stat-card:hover{transform:translateY(-2px);box-shadow:var(--sh-lg)}
.sc-icon{width:38px;height:38px;border-radius:10px;display:flex;align-items:center;justify-content:center;margin-bottom:10px}
.sc-icon svg{width:20px;height:20px}
.sc-val{font-size:28px;font-weight:700;line-height:1}
.sc-label{font-size:11px;color:var(--muted);margin-top:5px;font-weight:600}
.sc-sub{font-size:11px;margin-top:4px;font-weight:600}

/* ── TABLES ── */
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:8px 12px;background:var(--surface);color:var(--muted);font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;border-bottom:1px solid var(--border);white-space:nowrap}
th[onclick]{cursor:pointer}
th[onclick]:hover{color:var(--blue)}
td{padding:10px 12px;border-bottom:1px solid var(--border);vertical-align:middle}
tr:last-child td{border-bottom:none}
tr:hover td{background:var(--surface)}

/* ── BADGES ── */
.badge{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;font-weight:700;line-height:1.6;white-space:nowrap}
.b-blue{background:#dbeafe;color:#1e40af}
.b-teal{background:#cffafe;color:#0e7490}
.b-green{background:#dcfce7;color:#15803d}
.b-red{background:#fee2e2;color:#b91c1c}
.b-amber{background:#fef3c7;color:#92400e}
.b-gray{background:#f1f5f9;color:#64748b}
.b-purple{background:#ede9fe;color:#5b21b6}
.b-critical{background:#fee2e2;color:#b91c1c}
.b-moderate{background:#fef3c7;color:#92400e}
.b-stable{background:#dcfce7;color:#15803d}
.b-admitted{background:#dbeafe;color:#1e40af}

/* ── BUTTONS ── */
.btn{display:inline-flex;align-items:center;gap:5px;padding:7px 14px;border-radius:var(--r);border:1px solid var(--border);background:#fff;color:var(--text);font-size:12px;font-weight:600;cursor:pointer;transition:all .15s;font-family:var(--font);white-space:nowrap}
.btn:hover{background:var(--surface2);border-color:#cbd5e1}
.btn-primary{background:var(--blue);color:#fff;border-color:var(--blue)}
.btn-primary:hover{background:#1342b0;border-color:#1342b0}
.btn-teal{background:var(--teal);color:#fff;border-color:var(--teal)}
.btn-teal:hover{background:#0e7490;border-color:#0e7490}
.btn-green{background:var(--green);color:#fff;border-color:var(--green)}
.btn-green:hover{background:#166534;border-color:#166534}
.btn-red{background:var(--red);color:#fff;border-color:var(--red)}
.btn-red:hover{background:#b91c1c;border-color:#b91c1c}
.btn-amber{background:var(--amber);color:#fff;border-color:var(--amber)}
.btn-amber:hover{background:#92400e}
.btn-sm{font-size:11px;padding:5px 10px}
.btn-xs{font-size:10px;padding:3px 8px}

/* ── FILTERS ── */
.filter-bar{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.filter-pill{padding:4px 12px;border-radius:99px;font-size:11px;font-weight:700;cursor:pointer;border:1.5px solid var(--border);background:var(--surface2);color:var(--muted);transition:all .15s;user-select:none}
.filter-pill:hover,.filter-pill.active{background:var(--blue);color:#fff;border-color:var(--blue)}
.fp-critical.active{background:var(--red);border-color:var(--red)}
.fp-moderate.active{background:var(--amber);border-color:var(--amber)}
.fp-stable.active{background:var(--green);border-color:var(--green)}

/* ── VITALS ── */
.vital-4{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.vbox{background:var(--surface2);border-radius:var(--r);padding:10px;text-align:center}
.vval{font-size:18px;font-weight:700;font-family:var(--mono)}
.vlbl{font-size:10px;color:var(--muted);margin-top:3px;font-weight:600;text-transform:uppercase;letter-spacing:.04em}

/* ── ACTIVITY ── */
.act-item{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid var(--border)}
.act-item:last-child{border-bottom:none}
.act-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0;margin-top:4px}
.act-text{font-size:12px;font-weight:500}
.act-time{font-size:11px;color:var(--faint);margin-top:2px}

/* ── NOTIFICATIONS ── */
.ni{display:flex;gap:11px;padding:11px 14px;border-bottom:1px solid var(--border);cursor:pointer;transition:background .12s}
.ni:hover{background:var(--surface)}
.ni.unread{background:var(--blue-lt)}
.ni:last-child{border-bottom:none}
.ni-ico{width:32px;height:32px;border-radius:8px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.ni-ico svg{width:16px;height:16px}
.ni-unread-dot{width:8px;height:8px;border-radius:50%;background:var(--blue);flex-shrink:0;margin-top:4px}
.ni-body{flex:1;min-width:0}
.ni-title{font-size:12px;font-weight:700;color:var(--text)}
.ni-text{font-size:11px;color:var(--muted);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ni-meta{font-size:10px;color:var(--faint);margin-top:3px}

/* ── FORMS ── */
.form-row{display:grid;grid-template-columns:1fr;gap:12px;margin-bottom:12px}
.form-row.c2{grid-template-columns:1fr 1fr}
.form-row.c3{grid-template-columns:1fr 1fr 1fr}
@media(max-width:640px){.form-row.c2,.form-row.c3{grid-template-columns:1fr}}
.mfg{display:flex;flex-direction:column;gap:4px}
.mfg label{font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.mfg input,.mfg select,.mfg textarea{padding:9px 11px;border:1.5px solid var(--border);border-radius:var(--r);font-size:13px;font-family:var(--font);outline:none;background:#fff;color:var(--text);transition:border-color .15s}
.mfg input:focus,.mfg select:focus,.mfg textarea:focus{border-color:var(--blue)}
.mfg textarea{resize:vertical;min-height:70px}

/* ── MODALS ── */
.mbg{position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:200;display:flex;align-items:center;justify-content:center;padding:20px;opacity:0;pointer-events:none;transition:opacity .2s}
.mbg.open{opacity:1;pointer-events:all}
.modal{background:#fff;border-radius:var(--r-lg);width:100%;max-width:520px;max-height:90vh;display:flex;flex-direction:column;box-shadow:var(--sh-lg);transform:translateY(12px);transition:transform .2s}
.mbg.open .modal{transform:translateY(0)}
.modal-lg{max-width:680px}
.modal-xl{max-width:820px}
.mhead{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid var(--border);flex-shrink:0}
.mhead h3{font-size:15px;font-weight:700}
.mclose{background:none;border:none;font-size:22px;cursor:pointer;color:var(--muted);line-height:1;padding:0 4px;font-family:var(--font)}
.mclose:hover{color:var(--red)}
.mbody{padding:18px;overflow-y:auto;flex:1}
.mfoot{padding:13px 18px;border-top:1px solid var(--border);display:flex;justify-content:flex-end;gap:8px;flex-shrink:0}

/* ── TABS ── */
.tab-bar{display:flex;gap:4px;padding:10px 14px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.tbb{padding:5px 13px;border-radius:99px;border:1.5px solid var(--border);background:var(--surface2);font-size:11px;font-weight:700;cursor:pointer;color:var(--muted);font-family:var(--font)}
.tbb:hover{border-color:var(--blue);color:var(--blue)}
.tbb.active{background:var(--blue);color:#fff;border-color:var(--blue)}
.tc{display:none;padding:14px}
.tc.active{display:block}

/* ── BED CELLS ── */
.bed-cell{border-radius:var(--r);padding:8px 6px;text-align:center;cursor:pointer;transition:all .15s;border:1.5px solid transparent}
.bed-free{background:#d1fae5;border-color:#6ee7b7;color:#065f46}
.bed-free:hover{background:#a7f3d0;border-color:#34d399}
.bed-occ{background:#dbeafe;border-color:#93c5fd;color:#1e40af}
.bed-occ:hover{background:#bfdbfe;border-color:#60a5fa}
.bed-maint{background:#fef3c7;border-color:#fcd34d;color:#92400e}
.bed-maint:hover{background:#fde68a}

/* ── PAYMENT METHOD ── */
.pay-method{display:flex;align-items:center;gap:12px;padding:12px 14px;border:1.5px solid var(--border);border-radius:var(--r);cursor:pointer;margin-bottom:8px;transition:all .15s}
.pay-method:hover,.pay-method.sel{border-color:var(--blue);background:var(--blue-lt)}
.pay-icon{font-size:22px;width:36px;text-align:center}

/* ── TOAST ── */
.mc-toast{position:fixed;bottom:24px;right:24px;padding:11px 18px;border-radius:var(--r);font-size:13px;font-weight:600;box-shadow:var(--sh-lg);animation:toastIn .25s ease;z-index:9999;max-width:340px;background:#0f172a;color:#fff}
.mc-toast.err{background:var(--red)}
.mc-toast.warn{background:var(--amber)}
@keyframes toastIn{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@keyframes fadeIn{from{opacity:0;transform:translateY(5px)}to{opacity:1;transform:translateY(0)}}
.live-badge{background:linear-gradient(135deg,var(--blue),var(--teal));color:#fff;font-size:9px;font-weight:700;padding:2px 7px;border-radius:99px;letter-spacing:.06em;text-transform:uppercase;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.6}}
`;
  const style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);
})();


/* ── SESSION / AUTH ──────────────────────────────────────── */
const SESSION_KEY = 'mc_session';

function getSession() {
  try { return JSON.parse(sessionStorage.getItem(SESSION_KEY)); } catch { return null; }
}
function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
}
function saveSession(data) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(data));
}


/* ── API CLIENT ──────────────────────────────────────────── */
const API_BASE = '/api';

const API = {
  _headers() {
    const s = getSession();
    const h = { 'Content-Type': 'application/json' };
    if (s && s.token) h['Authorization'] = 'Bearer ' + s.token;
    return h;
  },
  async _request(method, path, body) {
    const opts = { method, headers: this._headers() };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const url = API_BASE + (path.startsWith('/') ? path : '/' + path);
    const res = await fetch(url, opts);
    let data;
    try { data = await res.json(); } catch { data = {}; }
    if (!res.ok) {
      const msg = data.detail || data.message || `HTTP ${res.status}`;
      throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
    return data;
  },
  get(path)          { return this._request('GET',    path); },
  post(path, body)   { return this._request('POST',   path, body ?? {}); },
  patch(path, body)  { return this._request('PATCH',  path, body ?? {}); },
  delete(path)       { return this._request('DELETE', path); },
};


/* ── SIDEBAR BUILDER ─────────────────────────────────────── */
function buildSidebar(nav, role, cu) {
  // Avatar initials
  const av = document.getElementById('sb-av');
  if (av) {
    const parts = (cu.name || '').split(' ');
    av.textContent = ((parts[0]?.[0] || '') + (parts[1]?.[0] || '')).toUpperCase();
  }
  const sbUn = document.getElementById('sb-un');
  if (sbUn) sbUn.textContent = cu.name || '';
  const sbUr = document.getElementById('sb-ur');
  if (sbUr) sbUr.textContent = cu.dept || role;
  const sbRole = document.getElementById('sb-role');
  if (sbRole) sbRole.textContent = role.charAt(0).toUpperCase() + role.slice(1) + ' Portal';

  const sbNav = document.getElementById('sb-nav');
  if (!sbNav) return;

  let lastSec = '';
  let html = '';
  nav.forEach(item => {
    if (item.sec !== lastSec) {
      html += `<div class="sb-sec">${item.sec}</div>`;
      lastSec = item.sec;
    }
    html += `<button class="nav-item" id="nav-${item.pg}" onclick="go('${item.pg}')">${svgIcon(item.ico)}<span>${item.lbl}</span></button>`;
  });
  sbNav.innerHTML = html;
}

function markActiveNav(pg) {
  document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));
  const el = document.getElementById('nav-' + pg);
  if (el) el.classList.add('active');
}


/* ── SVG ICONS ───────────────────────────────────────────── */
const ICONS = {
  grid:   '<polyline points="3 3 3 9 9 9 9 3 3 3"/><polyline points="15 3 15 9 21 9 21 3 15 3"/><polyline points="3 15 3 21 9 21 9 15 3 15"/><polyline points="15 15 15 21 21 21 21 15 15 15"/>',
  users:  '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  bed:    '<path d="M2 4v16"/><path d="M2 8h18a2 2 0 0 1 2 2v10"/><path d="M2 17h20"/><path d="M6 8v9"/>',
  clock:  '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  check:  '<polyline points="20 6 9 17 4 12"/>',
  bill:   '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>',
  people: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  bell:   '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
  alert:  '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  heart:  '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
  pill:   '<path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z"/><line x1="8.5" y1="8.5" x2="15.5" y2="15.5"/>',
  steth:  '<path d="M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3"/><path d="M8 15v1a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6v-4"/>',
  file:   '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
};

function svgIcon(name, color) {
  const d = ICONS[name] || ICONS.grid;
  return `<svg viewBox="0 0 24 24" fill="none" stroke="${color || 'currentColor'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:16px;height:16px">${d}</svg>`;
}

// Alias used in templates
function svg(name, color) { return svgIcon(name, color); }


/* ── SEVERITY HELPERS ────────────────────────────────────── */
function sevBg(s) {
  return {critical:'#fee2e2', moderate:'#fef3c7', stable:'#dcfce7'}[s] || '#f1f5f9';
}
function sevCol(s) {
  return {critical:'#b91c1c', moderate:'#92400e', stable:'#15803d'}[s] || '#64748b';
}


/* ── DATE / TIME HELPERS ─────────────────────────────────── */
function days(dateStr) {
  if (!dateStr) return '—';
  const diff = Date.now() - new Date(dateStr).getTime();
  return Math.max(0, Math.floor(diff / 86400000));
}

function fmtDt(str) {
  if (!str) return '—';
  try {
    const d = new Date(str);
    return d.toLocaleDateString('en-IN', {day:'2-digit', month:'short'}) + ' ' +
           d.toLocaleTimeString('en-IN', {hour:'2-digit', minute:'2-digit'});
  } catch { return str; }
}

function nowStr() {
  return new Date().toLocaleString('en-IN', {day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'});
}


/* ── TABLE SORT ──────────────────────────────────────────── */
function sT(th, col) {
  const table = th.closest('table');
  if (!table) return;
  const tbody = table.querySelector('tbody');
  if (!tbody) return;
  const rows = [...tbody.querySelectorAll('tr')];
  const asc = th.dataset.sort !== 'asc';
  th.dataset.sort = asc ? 'asc' : 'desc';
  rows.sort((a, b) => {
    const at = a.cells[col]?.textContent.trim() || '';
    const bt = b.cells[col]?.textContent.trim() || '';
    const an = parseFloat(at), bn = parseFloat(bt);
    if (!isNaN(an) && !isNaN(bn)) return asc ? an - bn : bn - an;
    return asc ? at.localeCompare(bt) : bt.localeCompare(at);
  });
  rows.forEach(r => tbody.appendChild(r));
}


/* ── TOAST ───────────────────────────────────────────────── */
function toast(msg, type) {
  const el = document.createElement('div');
  el.className = 'mc-toast' + (type ? ' ' + type : '');
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}


/* ── NOTIFICATION DOT ────────────────────────────────────── */
async function refreshDot(cu, role) {
  try {
    const data = await API.get('/notifications/unread-count');
    const count = data.count || 0;
    const dot = document.getElementById('ndot');
    if (dot) { dot.className = count > 0 ? 'ndot show' : 'ndot'; }
  } catch { /* silently fail */ }
}


/* ── NOTIFICATION MODAL ──────────────────────────────────── */
async function showNotifModal(goFn) {
  try {
    const notifs = await API.get('/notifications');
    let modal = document.getElementById('__notif_modal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = '__notif_modal';
      modal.className = 'mbg';
      modal.innerHTML = `
        <div class="modal" style="max-width:480px">
          <div class="mhead"><h3>🔔 Notifications</h3>
            <div style="display:flex;gap:8px;align-items:center">
              <button class="btn btn-xs btn-primary" onclick="markAllRead()">Mark All Read</button>
              <button class="mclose" onclick="document.getElementById('__notif_modal').classList.remove('open')">×</button>
            </div>
          </div>
          <div class="mbody" id="__notif_body" style="padding:0;max-height:60vh;overflow-y:auto"></div>
        </div>`;
      document.body.appendChild(modal);
      modal.addEventListener('click', e => { if (e.target === modal) modal.classList.remove('open'); });
    }
    const body = document.getElementById('__notif_body');
    body.innerHTML = notifs.length
      ? notifs.map(n => `
        <div class="ni ${!n.is_read ? 'unread' : ''}" onclick="handleNotifClick('${n.id}','${n.link_to||''}')">
          ${!n.is_read ? '<div class="ni-unread-dot"></div>' : ''}
          <div class="ni-ico" style="background:${n.priority==='Urgent'?'var(--red-lt)':n.priority==='High'?'var(--amber-lt)':'var(--blue-lt)'}">
            ${svg('bell', n.priority==='Urgent'?'#dc2626':n.priority==='High'?'#b45309':'#1a56db')}
          </div>
          <div class="ni-body">
            <div class="ni-title">${n.title}${!n.is_read?'<span class="badge b-blue" style="margin-left:5px;font-size:9px">NEW</span>':''}</div>
            <div class="ni-text">${(n.body||'').substring(0,70)}</div>
            <div class="ni-meta">${n.from_name} · ${fmtDt(n.created_at)}</div>
          </div>
        </div>`).join('')
      : '<div style="padding:32px;text-align:center;color:var(--faint);font-size:13px">No notifications</div>';
    modal.classList.add('open');
    window.__goFn = goFn;
  } catch(e) { toast(e.message, 'err'); }
}

async function handleNotifClick(id, linkTo) {
  try { await API.post('/notifications/' + id + '/read'); } catch {}
  document.getElementById('__notif_modal')?.classList.remove('open');
  refreshDot();
  if (linkTo && typeof window.__goFn === 'function') window.__goFn(linkTo);
}

async function markAllRead() {
  try { await API.post('/notifications/read-all'); } catch {}
  refreshDot();
  showNotifModal(window.__goFn);
}
