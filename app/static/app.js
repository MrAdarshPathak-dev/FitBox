const state = { members: [], memberId: null, route: 'dashboard', toastTimer: null };
const $ = (selector) => document.querySelector(selector);
const today = new Date().toISOString().slice(0, 10);

function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}
function prettyDate(value) { return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }); }
function showToast(message, bad = false) {
  const toast = $('#toast'); toast.textContent = message; toast.classList.toggle('bad', bad); toast.classList.add('show');
  clearTimeout(state.toastTimer); state.toastTimer = setTimeout(() => toast.classList.remove('show'), 3000);
}
async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, { credentials: 'same-origin', ...options, headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(options.headers || {}) } });
  if (response.status === 204) return null;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') showLogin();
    const detail = Array.isArray(body.detail) ? body.detail.map((e) => e.msg).join(' ') : body.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return body;
}
function showLogin() { $('#app-view').classList.add('hidden'); $('#login-view').classList.remove('hidden'); }
function showApp(email) { $('#login-view').classList.add('hidden'); $('#app-view').classList.remove('hidden'); $('#admin-email').textContent = email; }
function setRoute(route) {
  const valid = ['dashboard', 'members', 'announcements', 'member'];
  state.route = valid.includes(route) ? route : 'dashboard';
  document.querySelectorAll('.page-section').forEach((section) => section.classList.add('hidden'));
  const page = state.route === 'member' ? 'member-detail' : state.route;
  $(`#${page}-page`).classList.remove('hidden');
  const titles = { dashboard: 'Overview', members: 'Members', announcements: 'Announcements', member: 'Member profile' };
  $('#page-title').textContent = titles[state.route];
  document.querySelectorAll('.nav-link').forEach((link) => link.classList.toggle('active', link.hash === `#${state.route}` || (state.route === 'member' && link.hash === '#members')));
}
function navigate(route) { location.hash = route; }

function badge(status) { return `<span class="badge ${status}">${status === 'expiring' ? 'Expiring soon' : escapeHtml(status)}</span>`; }
function memberRows(members) {
  if (!members.length) return '<div class="empty-state">No members yet. Add your first member to get started.</div>';
  return `<table class="data-table"><thead><tr><th>Member</th><th>Phone</th><th>Membership ends</th><th>Status</th></tr></thead><tbody>${members.map((m) => `<tr><td><a class="member-link" href="#member/${m.id}">${escapeHtml(m.name)}</a></td><td>${escapeHtml(m.phone || '—')}</td><td>${prettyDate(m.membership_end)}</td><td>${badge(m.status)}</td></tr>`).join('')}</tbody></table>`;
}
async function loadDashboard() {
  const data = await api('/dashboard');
  $('#total-count').textContent = data.total_members; $('#active-count').textContent = data.active_members; $('#expiring-count').textContent = data.expiring_members;
  $('#expiry-caption').textContent = `Next ${data.expiry_window_days} days`;
  $('#expiring-list').innerHTML = data.expiring.length ? memberRows(data.expiring) : '<div class="empty-state">You’re all caught up. No memberships ending soon.</div>';
}
async function loadMembers(search = '') {
  state.members = await api(`/members${search ? `?search=${encodeURIComponent(search)}` : ''}`);
  $('#members-list').innerHTML = memberRows(state.members);
  $('#member-count-label').textContent = `${state.members.length} member${state.members.length === 1 ? '' : 's'}`;
}
async function openMember(id) {
  state.memberId = Number(id);
  const [member, progress] = await Promise.all([api(`/members/${id}`), api(`/members/${id}/progress`)]);
  $('#profile-name').textContent = member.name;
  $('#profile-contact').textContent = [member.email, member.phone].filter(Boolean).join(' · ') || 'No contact details';
  $('#profile-start').textContent = prettyDate(member.membership_start); $('#profile-end').textContent = prettyDate(member.membership_end);
  $('#profile-notes').textContent = member.notes || '—';
  $('#profile-status').innerHTML = `Membership status: ${badge(member.status)}`;
  $('#progress-form').elements.recorded_on.value = today;
  $('#progress-list').innerHTML = progress.length ? progress.map((entry) => `<div class="progress-row"><span><strong>${prettyDate(entry.recorded_on)}</strong><br><small>${escapeHtml(entry.notes || '')}</small></span><span>${entry.weight_kg ? `${entry.weight_kg} kg` : ''}${entry.weight_kg && entry.waist_cm ? ' · ' : ''}${entry.waist_cm ? `${entry.waist_cm} cm waist` : ''}</span></div>`).join('') : '<div class="empty-state">No measurements recorded yet.</div>';
  setRoute('member');
}
async function loadAnnouncements() {
  const announcements = await api('/announcements');
  $('#announcements-list').innerHTML = announcements.length ? announcements.map((item) => `<article class="announcement-card"><h3>${escapeHtml(item.title)}</h3><time>${new Date(item.created_at).toLocaleString()}</time><p>${escapeHtml(item.body)}</p></article>`).join('') : '<div class="empty-state">No announcements yet.</div>';
}
async function refresh() {
  const route = location.hash.slice(1) || 'dashboard';
  try {
    if (route.startsWith('member/')) await openMember(route.split('/')[1]);
    else {
      setRoute(route);
      if (route === 'members') await loadMembers($('#member-search').value);
      if (route === 'dashboard') await loadDashboard();
      if (route === 'announcements') await loadAnnouncements();
    }
  } catch (error) { showToast(error.message, true); }
}
function resetMemberForm(member = null) {
  const form = $('#member-form'); form.reset(); $('#member-form-error').textContent = '';
  form.elements.id.value = member?.id || '';
  $('#member-dialog-title').textContent = member ? 'Edit member' : 'Add a member';
  form.elements.name.value = member?.name || '';
  form.elements.email.value = member?.email || '';
  form.elements.phone.value = member?.phone || '';
  form.elements.membership_start.value = member?.membership_start || today;
  form.elements.membership_end.value = member?.membership_end || today;
  form.elements.notes.value = member?.notes || '';
  $('#member-dialog').showModal();
}

$('#login-form').addEventListener('submit', async (event) => {
  event.preventDefault(); $('#login-error').textContent = '';
  const form = new FormData(event.currentTarget);
  try { const admin = await api('/auth/login', { method: 'POST', body: JSON.stringify({ email: form.get('email'), password: form.get('password') }) }); showApp(admin.email); navigate('dashboard'); await refresh(); }
  catch (error) { $('#login-error').textContent = error.message; }
});
$('#logout-button').addEventListener('click', async () => { try { await api('/auth/logout', { method: 'POST' }); } finally { showLogin(); navigate('dashboard'); } });
$('#top-add-member').addEventListener('click', () => resetMemberForm());
$('#add-member').addEventListener('click', () => resetMemberForm());
$('#close-dialog').addEventListener('click', () => $('#member-dialog').close());
$('#cancel-dialog').addEventListener('click', () => $('#member-dialog').close());
$('#member-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const form = new FormData(event.currentTarget); const id = form.get('id');
  const payload = Object.fromEntries(['name', 'email', 'phone', 'membership_start', 'membership_end', 'notes'].map((key) => [key, form.get(key) || null]));
  try { await api(`/members${id ? `/${id}` : ''}`, { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) }); $('#member-dialog').close(); showToast(id ? 'Member updated.' : 'Member added.'); await refresh(); }
  catch (error) { $('#member-form-error').textContent = error.message; }
});
$('#member-search').addEventListener('input', (event) => loadMembers(event.target.value).catch((error) => showToast(error.message, true)));
$('#back-members').addEventListener('click', () => navigate('members'));
$('#edit-member').addEventListener('click', async () => { try { resetMemberForm(await api(`/members/${state.memberId}`)); } catch (error) { showToast(error.message, true); } });
$('#delete-member').addEventListener('click', async () => {
  const memberName = $('#profile-name').textContent;
  if (!window.confirm(`Delete ${memberName} and their progress records? This cannot be undone.`)) return;
  try { await api(`/members/${state.memberId}`, { method: 'DELETE' }); showToast('Member deleted.'); navigate('members'); } catch (error) { showToast(error.message, true); }
});
$('#progress-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const form = new FormData(event.currentTarget);
  const payload = { recorded_on: form.get('recorded_on'), weight_kg: form.get('weight_kg') ? Number(form.get('weight_kg')) : null, waist_cm: form.get('waist_cm') ? Number(form.get('waist_cm')) : null, notes: null };
  try { await api(`/members/${state.memberId}/progress`, { method: 'POST', body: JSON.stringify(payload) }); showToast('Progress saved.'); await openMember(state.memberId); }
  catch (error) { showToast(error.message, true); }
});
$('#announcement-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const form = new FormData(event.currentTarget);
  try { await api('/announcements', { method: 'POST', body: JSON.stringify({ title: form.get('title'), body: form.get('body') }) }); event.currentTarget.reset(); showToast('Announcement published.'); await loadAnnouncements(); }
  catch (error) { showToast(error.message, true); }
});
$('#today-label').textContent = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' }).toUpperCase();
window.addEventListener('hashchange', () => refresh());

api('/auth/me').then((admin) => { showApp(admin.email); refresh(); }).catch(() => showLogin());
