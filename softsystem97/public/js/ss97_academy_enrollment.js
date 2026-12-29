(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const catalog = $("academy-training-catalog");
  if (!catalog) return;
  const root = $("academy-enrollments");
  const profile = $("academy-student-profile");
  const lang = $("academy-lang");
  const status = $("academy-enrollment-status");
  const prefix = "softsystem97.softsystem97.doctype.ss97_academy_enrollment.";
  const endpoint = prefix + "ss97_academy_enrollment.";
  let tracks = [];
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
      frappe.call({method: /^(billing|learning)\./.test(method) ? prefix + method : endpoint + method, args, type,
        callback: r => r.exc || !r.message ? reject(Error("Inscription non confirmée.")) : resolve(r.message),
        error: () => reject(Error("Opération indisponible. Réessayez ou contactez SS97."))});
    });
  }
  function render() {
    catalog.replaceChildren();
    const language = lang.value;
    for (const course of tracks) {
      const code = course.track;
      const card = node("article", "", catalog);
      node("h4", code + " — " + (course.labels[language] || course.labels.fr), card);
      node("p", course.price_eur == null ? "Tarif à définir · paiement non ouvert" : "Tarif : " + course.price_eur + " EUR", card);
      const preview = node("button", "Découvrir la formation (FR)", card);
      preview.type = "button";
      const previewPanel = node("div", "", card); previewPanel.hidden = true;
      preview.onclick = async () => {
        if (!previewPanel.hidden) { previewPanel.hidden = true; previewPanel.replaceChildren(); return; }
        preview.disabled = true;
        try {
          const result = await rpc("learning.public_preview", {track:code});
          if (result.track !== code) throw Error("Aperçu indisponible.");
          previewPanel.replaceChildren();
          node("h5", result.title, previewPanel);
          node("p", result.body, previewPanel);
          previewPanel.hidden = false;
        } catch (error) { say(error.message); }
        finally { preview.disabled = false; }
      };
      const row = rows.find(r => r.track === code);
      if (!root) {
        const link = node("a", "Créer un compte ou me connecter", card);
        link.href = "/login?redirect-to=%2Fss97-academy";
      } else if (row) {
        node("p", "Demande enregistrée : " + stateLabel(row.state), card);
        if (row.validated_on) node("p", "Formation validée : " + row.validated_on, card);
        if (course.checkout_enabled && row.sales_invoice && row.state === "PENDING_PAYMENT") {
          const pay = node("button", "Payer avec Stripe", card);
          pay.type = "button"; pay.disabled = busy || !ready;
          pay.onclick = () => payCourse(code);
        }
        if (course.checkout_enabled && row.sales_invoice && ["PENDING_PAYMENT", "ACTIVE"].includes(row.state)) {
          const check = node("button", "Vérifier mon paiement", card);
          check.type = "button"; check.disabled = busy || !ready;
          check.onclick = () => checkPayment(code);
        }
        if (row.state === "ACTIVE" && course.checkout_enabled) {
          const open = node("button", "Accéder à ma formation", card);
          open.type = "button"; open.disabled = busy || !ready;
          open.onclick = () => openCourse(code);
        }
        if (!course.checkout_enabled) node("p", "Commercialisation en préparation.", card);
        else if (!row.sales_invoice) node("p", "Facture en cours de préparation.", card);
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
    ready = false;
    try {
      const courses = await rpc("public_catalog");
      if (!Array.isArray(courses) || !courses.every(c => c && c.track && c.labels)) throw Error("Catalogue indisponible.");
      tracks = courses;
    } catch (error) {
      // Keep the server-rendered catalogue and free previews available when an API call fails.
      say("Le catalogue reste consultable. " + error.message);
      return;
    }
    if (!root) { render(); return; }
    try {
      const data = await rpc("my_profile");
      profile.textContent = "Mon profil : " + data.full_name;
      rows = data.enrollments;
      ready = true;
    } catch (error) {
      profile.textContent = "Utilisez un compte apprenant personnel pour suivre vos inscriptions.";
      say("Catalogue consultable. Inscription indisponible pour cette session.");
    }
    render();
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
  async function payCourse(track) {
    if (busy || !ready) return;
    busy = true; render();
    try {
      const result = await rpc("billing.checkout", {track}, "POST");
      const target = new URL(result.checkout_url);
      if (target.protocol !== "https:" || target.hostname !== "checkout.stripe.com" || target.username || target.password) throw Error("Adresse Stripe non confirmée.");
      window.location.assign(target.href);
    } catch (error) { say(error.message); }
    finally { busy = false; render(); }
  }
  async function checkPayment(track) {
    if (busy || !ready) return;
    busy = true; render();
    try {
      const result = await rpc("billing.refresh_payment", {track}, "POST");
      if (result.track !== track) throw Error("Inscription non confirmée.");
      say(result.access === true ? "Paiement vérifié. Inscription active." : "Accès non confirmé.");
      await load();
    } catch (error) { say(error.message); }
    finally { busy = false; render(); }
  }
  async function openCourse(track) {
    if (busy || !ready || !root) return;
    const panel = $("academy-course-panel");
    if (!panel) return;
    busy = true; render(); panel.hidden = true; panel.replaceChildren();
    try {
      const language = lang.value;
      const data = await rpc("learning.my_course", {track, language});
      if (data.track !== track || !Array.isArray(data.lessons)) throw Error("Formation non confirmée.");
      node("h2", "Ma formation", panel);
      const close = node("button", "Fermer", panel);
      close.type = "button"; close.onclick = () => { panel.hidden = true; panel.replaceChildren(); };
      for (const lesson of data.lessons) {
        const section = node("article", "", panel);
        node("h3", lesson.title, section);
        const body = node("p", lesson.body, section); body.style.whiteSpace = "pre-wrap";
        node("p", lesson.completed ? "Leçon validée" : "À valider", section);
        node("p", lesson.question, section);
        const note = node("p", "", section); note.setAttribute("role", "status");
        const buttons = lesson.options.map((option, answer) => {
          const b = node("button", option, section); b.type = "button";
          b.onclick = async () => {
            if (busy) return;
            busy = true; buttons.forEach(x => { x.disabled = true; });
            try {
              const result = await rpc("learning.submit_lesson", {track, lesson_id:lesson.id, answer, language}, "POST");
              note.textContent = (result.correct ? "Bonne réponse. " : "Réessayez. ") + result.completed + " / " + result.total + " leçons validées.";
              if (result.correct) section.querySelectorAll("p")[1].textContent = "Leçon validée";
            } catch (error) { note.textContent = error.message; }
            finally { busy = false; buttons.forEach(x => { x.disabled = false; }); }
          };
          return b;
        });
      }
      panel.hidden = false; panel.scrollIntoView({block:"start"});
    } catch (error) { say(error.message); }
    finally { busy = false; render(); }
  }
  lang.addEventListener("change", () => {
    const panel = $("academy-course-panel"); if (panel) { panel.hidden = true; panel.replaceChildren(); }
    if (tracks.length) render();
  });
  if (window.frappe && typeof frappe.ready === "function") frappe.ready(load);
  else if (document.readyState === "complete") load();
  else window.addEventListener("load", load, {once:true});
})();
