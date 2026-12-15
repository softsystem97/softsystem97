/* SS97 V1 remote session coordination, intentionally no desktop streaming. */
(() => {
  'use strict';
  const $ = id => document.getElementById('remote-' + id);
  if (!$('prepare')) return;
  const prefix = '/api/method/softsystem97.remote.api.';
  const query = new URLSearchParams(window.location.search);
  const ticketFromMission = query.get('ticket')?.trim();
  const entryAudience = query.get('audience') === 'client' ? 'client' : 'technician';
  const invitationStates = ['CREATED', 'CLIENT_READY', 'CLIENT_APPROVED'];
  const terminalStates = ['DECLINED', 'ENDED', 'EXPIRED', 'ERROR'];
  const labels = {
    CREATED: 'Invitation préparée', CLIENT_READY: 'En attente de l’accord du client',
    CLIENT_APPROVED: 'Accord du portail reçu', ACTIVE: 'Session en cours',
    DECLINED: 'Refusée', ENDED: 'Terminée', EXPIRED: 'Expirée', ERROR: 'À vérifier',
  };
  let current = null;
  let audience = 'client';
  let busy = false;
  let polling = false;
  let currentState = null;
  let revision = 0;

  function message(text) { $('message').textContent = text; }
  async function call(method, args, write = false) {
    const url = prefix + method + (write ? '' : '?' + new URLSearchParams(args));
    const response = await fetch(url, {
      method: write ? 'POST' : 'GET', credentials: 'same-origin', redirect: 'error',
      headers: write ? { 'Content-Type': 'application/x-www-form-urlencoded',
        'X-Frappe-CSRF-Token': frappe.csrf_token } : {},
      body: write ? new URLSearchParams(args) : undefined,
    });
    if (!response.ok) {
      throw Error(response.status === 403 ? 'Accès non autorisé ou demande expirée.' :
        'Opération indisponible. Vérifiez votre connexion et votre ticket.');
    }
    return (await response.json()).message;
  }
  const act = async (button, fn) => {
    if (busy || !button) return;
    busy = true; revision++;
    button.disabled = true; message('');
    try { await fn(); } catch (error) { message(error.message); }
    finally { button.disabled = false; busy = false; }
  };
  function showSession(session, asAudience) {
    if (session.session_id !== current || asAudience !== 'technician' || session.state !== 'CREATED') {
      $('code').textContent = '';
      $('code-panel').hidden = true;
    }
    current = session.session_id;
    currentState = session.state;
    audience = asAudience;
    $('status-panel').hidden = false;
    const active = session.state === 'ACTIVE' && session.engine_connected === true;
    const label = session.state === 'ACTIVE' && !active ? 'Connexion à confirmer' : labels[session.state];
    $('status').textContent = 'Ticket ' + session.ticket_name +
      ' — ' + (label || 'À vérifier') +
      (invitationStates.includes(session.state) ? ' — invitation valable jusqu’au ' + session.expires_at : '');
    $('stop').hidden = terminalStates.includes(session.state);
    $('client-session').hidden = asAudience !== 'client' || session.state !== 'CLIENT_READY';
    $('client-details').textContent = 'Technicien : ' + session.technician +
      ' — ticket : ' + session.ticket_name;
  }
  $('prepare').onsubmit = event => {
    event.preventDefault();
    act(event.submitter, async () => {
      const session = await call('prepare_session', { ticket_name: $('ticket').value.trim() }, true);
      showSession(session, 'technician');
      $('code').textContent = session.join_code;
      $('code-panel').hidden = false;
      message('Session préparée. Aucun contrôle à distance n’est ouvert.');
    });
  };
  $('join').onsubmit = event => {
    event.preventDefault();
    act(event.submitter, async () => {
      const session = await call('join_session', { join_code: $('join-code').value }, true);
      $('join-code').value = '';
      showSession(session, 'client');
      message('Code reconnu : vérifiez l’identité du technicien avant d’accepter.');
    });
  };
  async function decide(approve, button) {
    if (!current) return;
    await act(button, async () => {
      const session = await call('decide_session', { session_id: current, approve: approve ? '1' : '0' }, true);
      showSession(session, 'client');
      message(approve ? 'Accord portail enregistré. Le contrôle écran reste désactivé.' : 'Assistance refusée.');
    });
  }
  $('approve').onclick = () => decide(true, $('approve'));
  $('decline').onclick = () => decide(false, $('decline'));
  $('refresh').onclick = () => {
    if (!current) return;
    act($('refresh'), async () => showSession(await call('get_session',
      { session_id: current, audience }), audience));
  };
  $('stop').onclick = () => {
    if (!current) return;
    act($('stop'), async () => {
      const session = await call('end_session', { session_id: current, audience }, true);
      showSession(session, audience);
      message('Demande terminée.');
    });
  };
  // Poll only the current authorized session. Never infer desktop consent.
  async function refreshCurrent() {
    if (!current || busy || polling || document.hidden || terminalStates.includes(currentState)) return;
    const id = current, role = audience, version = revision;
    polling = true;
    try {
      const data = await call('get_session', {session_id: id, audience: role});
      if (!busy && revision === version && current === id && audience === role && data.session_id === id) {
        showSession(data, role);
      }
    } catch (error) {
      if (!busy && revision === version && current === id) {
        $('code').textContent = '';
        $('code-panel').hidden = true;
        $('client-session').hidden = true;
        $('status').textContent = 'État non confirmé — actualisation nécessaire.';
        message(error.message);
      }
    } finally { polling = false; }
  }
  const refreshTimer = window.setInterval(refreshCurrent, 5000);
  window.addEventListener('pagehide', () => window.clearInterval(refreshTimer), {once: true});
  document.addEventListener('visibilitychange', refreshCurrent);
  if (ticketFromMission && ticketFromMission.length <= $('ticket').maxLength) {
    if (entryAudience === 'technician') $('ticket').value = ticketFromMission;
    const entryButton = $(entryAudience === 'client' ? 'join' : 'prepare').querySelector('button');
    act(entryButton, async () => {
      const {sessions} = await call('ticket_remote_history', {
        ticket_name: ticketFromMission, audience: entryAudience,
      });
      if (current) return;
      const pending = sessions.find(session => invitationStates.includes(session.state) ||
        session.state === 'ACTIVE');
      if (!pending) { message('Aucune assistance en cours pour ce ticket.'); return; }
      if (entryAudience === 'client' && pending.state === 'CREATED') {
        message('Saisissez le code à usage unique communiqué par votre technicien.');
        return; // Never bypass consumption of the invitation code.
      }
      showSession(pending, entryAudience);
      if (pending.state === 'CREATED') {
        message('Si vous n’avez plus le code, terminez cette demande puis créez une nouvelle invitation.');
      }
    });
  }
})();
