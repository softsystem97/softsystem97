(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const catalog = $("academy-training-catalog");
  if (!catalog) return;
  const root = $("academy-enrollments");
  const profile = $("academy-student-profile");
  const lang = $("academy-lang");
  const status = $("academy-enrollment-status");
  const endpoint = "softsystem97.softsystem97.doctype.ss97_academy_enrollment.ss97_academy_enrollment.";
  const tracks = [
    ["N2", "Informatique généraliste", "IT support", "Soporte informático", "Sipò enfòmatik"],
    ["N3", "Informatique bancaire", "Banking IT", "Informática bancaria", "Enfòmatik bankè"],
    ["N4", "Cybersécurité", "Cybersecurity", "Ciberseguridad", "Sekirite enfòmatik"]
  ];
  const languageCodes = ["fr", "en", "es", "ht"];
  let rows = [];
  let ready = false, busy = false;
  const say = message => { status.textContent = message; };
  function node(tag, text, parent) {
    const e = document.createElement(tag);
    e.textContent = text;
    parent.appendChild(e);
    return e;
  }
  function rpc(method, args = {}, type = "GET") {
    return new Promise((resolve, reject) => {
      if (!window.frappe || typeof frappe.call !== "function") {
        reject(Error("Service d'inscription indisponible.")); return;
      }
      frappe.call({method: endpoint + method, args, type,
        callback: r => r.exc || !r.message ? reject(Error("Inscription non confirmée.")) : resolve(r.message),
        error: () => reject(Error("Opération indisponible. Réessayez ou contactez SS97."))});
    });
  }
  function render() {
    catalog.replaceChildren();
    const index = Math.max(0, languageCodes.indexOf(lang.value));
    for (const [code, ...titles] of tracks) {
      const card = node("article", "", catalog);
      node("h4", code + " — " + titles[index], card);
      node("p", "Tarif à définir · paiement non ouvert", card);
      const row = rows.find(r => r.track === code);
      if (!root) {
        const link = node("a", "Créer un compte ou me connecter", card);
        link.href = "/login?redirect-to=%2Fss97-academy";
      } else if (row) {
        node("p", "Demande enregistrée : " + stateLabel(row.state), card);
      } else {
        const b = node("button", "Demander mon inscription", card);
        b.type = "button";
        b.disabled = busy || !ready;
        b.onclick = () => enroll(code);
      }
    }
    if (root) {
      root.replaceChildren();
      node("h3", "Mes inscriptions", root);
      if (!rows.length) node("p", "Aucune inscription enregistrée.", root);
      for (const row of rows) node("p", row.track + " — " + stateLabel(row.state), root);
    }
  }
  function stateLabel(state) {
    return ({PENDING_PAYMENT:"En attente de paiement", ACTIVE:"Inscription active",
      SUSPENDED:"Suspendue", CANCELLED:"Annulée"})[state] || "À vérifier";
  }
  async function load() {
    if (!root) return;
    ready = false; render();
    try {
      const data = await rpc("my_profile");
      profile.textContent = "Mon profil : " + data.full_name;
      rows = data.enrollments;
      ready = true;
    } catch (error) { say(error.message); }
    finally { render(); }
  }
  async function enroll(track) {
    if (!ready || busy || rows.some(r => r.track === track)) return;
    busy = true; render();
    try {
      const row = await rpc("enroll", {track, language: lang.value}, "POST");
      if (row.track !== track) throw Error("Inscription non confirmée.");
      rows = rows.filter(r => r.track !== track).concat([row]);
      say("Demande enregistrée. Aucun paiement effectué ni accès payant débloqué.");
    } catch (error) { say(error.message); }
    finally { busy = false; render(); }
  }
  lang.addEventListener("change", render);
  render();
  if (root && window.frappe && typeof frappe.ready === "function") frappe.ready(load);
  else if (root) window.addEventListener("load", load, {once:true});
})();
