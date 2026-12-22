"""Présélection SS97 sur le seul site de test, sans ouverture de navigateur."""
from pathlib import Path
import tempfile,os,sys,json,traceback
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
P='SS97 Technician Profile'
A='SS97 Technician Application'
N='SS97 Technician Notice'
E='SS97 Technician OS Event'
def require(ok,reason):
    if not ok:raise ValueError(reason)
OLD='SS97 Candidate'
NEW='Candidat SS97'
AUTO={'All','Guest','Website User'}
EX='ss97_technician_exams'
def users(f,lock=False):
    data=[]
    for ref,kind in [('SS97-TECH-00278','FREELANCE'),('SS97-TECH-00279','EMPLOYEE')]:
        u=f.db.get_value(A,ref,'portal_user',for_update=lock)
        require(u and u not in ('Administrator','Guest',f.session.user) and not any(u==a[1] for a in data),'Lien candidat incorrect')
        require(f.db.count(A,{'portal_user':u})==1 and f.db.count(P,{'candidate_user':u})==1,'Lien multiple')
        prof=f.db.get_value(P,{'candidate_user':u},['track','state','engagement'],for_update=lock)
        require(prof and tuple(prof)==('L2','IN_REVIEW',kind),'Dossier différent')
        doc=f.get_doc('User',u,for_update=lock)
        require(doc.user_type=='Website User' and doc.enabled and not doc.get('role_profile_name'),'Compte non admissible')
        assigned=[r.role for r in doc.roles]
        require(assigned in ([OLD],[NEW]) and set(f.get_roles(u))-AUTO==set(assigned),'Rôles supplémentaires ou différents')
        data.append((ref,u,assigned[0],str(doc.modified)))
    return data
def guard(f):
    role=f.db.get_value('Role',NEW,['disabled','desk_access'],as_dict=True,for_update=True)
    require(not role or (not role.disabled and not role.desk_access),'Rôle désactivé ou accès au bureau')
    for dt in ('DocPerm','Custom DocPerm'):
        require(not f.db.exists(dt,{'role':NEW}),'Permissions supplémentaires sur le rôle français, revue nécessaire')
    return bool(role)
def test(f,tech,ex,items):
    actor=f.session.user
    before=f.conf.get(EX)
    try:
        f.conf[EX]=dict(before or {},enabled=True)
        for ref,u,_,_ in items:
            f.clear_cache(user=u)
            try:
                f.set_user(u)
                require(f.db.get_value('User',u,'user_type')=='Website User' and set(f.get_roles(u))-AUTO=={NEW},'Rôle inattendu')
                require(tech._can_apply(u),'Compte refusé par le portail')
                w=tech.get_my_workspace()
                require(w.get('profile',{}).get('state')=='IN_REVIEW' and w.get('missions')==[],'Espace à vérifier')
                require([x['code'] for x in ex.get_catalog()['tracks']]==['L2'],'Catalogue différent')
                ex._require_selected_track(u,'L2')
                for other in ['BANK','CYBER']:
                    try:ex._require_selected_track(u,other)
                    except f.PermissionError:continue
                    raise ValueError('Accès hors filière')
                try:tech._my_active_profile()
                except f.PermissionError:pass
                else:raise ValueError('Accès actif inattendu')
                print(ref,'catalogue N2 seul OK | missions refusées')
            finally:f.set_user(actor)
    finally:f.conf[EX]=before
def run(f,folder,ask=input):
    from softsystem97.technician_os import api as tech
    from softsystem97.technician_exams import api as ex
    tech._enabled()
    require(tech._manager()==f.session.user and 'System Manager' in f.get_roles(f.session.user),'Responsable requis')
    safe=set(getattr(tech,'SAFE_CANDIDATE_ROLES',()))
    require(NEW in safe and OLD not in safe,'Vérifier la liste de rôles de cette version')
    require(not (f.conf.get(EX) or {}).get('enabled'),'Examens déjà ouverts, aucune modification')
    initial=users(f)
    present=guard(f)
    f.db.rollback()
    edits=[a for a in initial if a[2]==OLD]
    if edits:
        print('Site test uniquement | remplacement du rôle',OLD,'par',NEW,'sur',len(edits),'compte(s)')
        if not present:print('Création du rôle candidat sans bureau et sans permission documentaire.')
        if ask('Confirmer la modification de ces comptes web de test ? O/N > ').strip().upper()!='O':
            print('Annulé sans modification');return
    try:
        require(users(f,True)==initial and guard(f)==present,'État modifié depuis le contrôle')
        f.flags.mute_emails=True
        if edits:
            (folder/'avant.json').write_text(json.dumps(initial))
            if not present:
                f.get_doc(dict(doctype='Role',role_name=NEW,desk_access=0,disabled=0)).insert()
                require(guard(f),'Création de rôle non confirmée')
            for ref,u,_,_ in edits:
                doc=f.get_doc('User',u,for_update=True)
                require([r.role for r in doc.roles]==[OLD],'Rôle modifié')
                doc.roles[0].role=NEW
                doc.save()
        test(f,tech,ex,initial)
        require(all(a[2]==NEW for a in users(f,True)),'Modification non confirmée')
        f.db.commit()
    except BaseException:
        f.db.rollback()
        for _,u,_,_ in initial:f.clear_cache(user=u)
        raise
    print('Rôles vérifiés | comptes corrigés',len(edits),'| examens désactivés | aucune tentative')
UI={'www/ss97-tech-os.html': '{% extends "templates/web.html" %}\n{% block page_content %}\n<style>\n.ss97-tech{max-width:75rem;margin:1rem auto;padding:1.25rem;color:#17293b;background:#f7f9fc;border:1px solid #d6e1ec;border-radius:18px;box-shadow:0 12px 30px rgba(9,24,40,.12)}\n.ss97-tech h1{font-size:clamp(2rem,4vw,2.7rem);margin:0 0 .4rem;color:#162b43}\n.ss97-tech .intro{color:#43576c;max-width:55rem}\n.ss97-tech .tracks{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:1rem;margin:1.5rem 0}\n.ss97-tech .track{border:2px solid #dae1e8;background:#fff;padding:1rem;border-radius:14px}\n.ss97-tech .track.l2{border-left:6px solid #1976b8}\n.ss97-tech .track.bank{border-left:6px solid #8056b6}\n.ss97-tech .track.cyber{border-left:6px solid #b43b43}\n.ss97-tech[data-track="L2"] .panel{border-top:4px solid #1976b8}\n.ss97-tech[data-track="BANK"] .panel{border-top:4px solid #8056b6}\n.ss97-tech[data-track="CYBER"] .panel{border-top:4px solid #b43b43}\n.ss97-tech .panel{background:#fff;border:1px solid #cbd8e5;border-radius:14px;padding:1.25rem;margin:1rem 0}\n.ss97-tech .mission{border-top:1px solid #dce4ec;padding:.9rem 0}\n.ss97-tech button,.ss97-tech select,.ss97-tech textarea{font:inherit;border-radius:7px;padding:.65rem}\n.ss97-tech button{background:#155b80;color:white;border:0;cursor:pointer;margin:.35rem .4rem .35rem 0}\n.ss97-tech button:disabled{opacity:.5;cursor:default}\n.ss97-tech select,.ss97-tech textarea{border:1px solid #adbfcf;max-width:100%;width:100%}\n.ss97-tech .warning{background:#fff5e3;border-left:4px solid #a76e22;padding:.9rem}\n.ss97-tech #tech-status{font-weight:600;min-height:1.5rem}\n.ss97-tech [hidden]{display:none!important}\n</style>\n<main class="ss97-tech">\n<h1>SS97 TECH OS</h1>\n<p class="intro">Votre espace professionnel Soft System 97 : habilitation, fiches de route, rapports et missions. Trois spécialités séparées. Les contrats sont vérifiés par l\'administration et aucun virement n\'est initié depuis ce portail.</p>\n<div class="tracks" aria-label="Spécialités des techniciens">\n  <div class="track l2"><strong>N2 — Généraliste</strong><p>Assistance PC, logiciels et réseaux.</p></div>\n  <div class="track bank"><strong>N3 — Bancaire</strong><p>Interventions bancaires soumises à autorisation supplémentaire.</p></div>\n  <div class="track cyber"><strong>N4 — Cybersécurité</strong><p>Missions sensibles et deuxième validation indépendante.</p></div>\n</div>\n<p class="warning">Pour une première candidature, commencez par <a href="/recrutement">la page Recrutement</a>. L\'espace privé TECH OS est réservé aux comptes professionnels éligibles après contrôle. Une candidature générale ne crée pas automatiquement une habilitation N2, N3 ou N4.</p>\n{% if is_guest %}\n<p class="warning">Connectez-vous pour consulter votre propre dossier.</p>\n<a href="/login?redirect-to=%2Fss97-tech-os">Se connecter</a>\n<p>Vous n\'avez pas encore de compte professionnel ? <a href="/login?redirect-to=%2Fss97-tech-os#signup">Créer un compte puis confirmer votre adresse email</a>. Un compte client existant ne peut pas devenir un compte technicien.</p>\n{% else %}\n<p id="tech-status" aria-live="polite" role="status">Chargement de votre espace privé…</p>\n<section id="tech-apply" class="panel" hidden>\n  <h2>Candidature technicien</h2>\n  <p>Votre choix de spécialité est soumis à examen et à une vérification humaine.</p>\n  <form id="tech-apply-form">\n    <label for="tech-engagement">Type de candidature</label>\n    <select id="tech-engagement" required>\n      <option value="FREELANCE">Indépendant</option>\n      <option value="EMPLOYEE">Salarié</option>\n    </select>\n    <label for="tech-track">Votre spécialité</label>\n    <select id="tech-track" required></select>\n    <button type="submit">Déposer ma candidature</button>\n  </form>\n</section>\n<section id="tech-profile" class="panel" hidden>\n  <h2>Mon dossier professionnel</h2>\n  <p id="tech-track-label"></p>\n  <p>Statut : <strong id="tech-profile-state"></strong></p>\n  <p id="tech-profile-help"></p>\n  <p><a id="tech-universe-link" href="#" hidden>Ouvrir mon espace spécialisé</a></p>\n</section>\n<section id="tech-documents" class="panel" hidden>\n  <h2>Mes justificatifs professionnels</h2>\n  <p>Déposez votre pièce d\'identité et votre diplôme ou justificatif de compétence. Si votre diplôme est perdu, vous pouvez proposer une attestation de l\'établissement ou une attestation professionnelle vérifiable. PDF, JPG ou PNG, 8 Mo maximum par pièce.</p>\n  <p class="warning">Ne déposez jamais votre RIB, vos codes d\'accès ou un mot de passe ici. Les justificatifs sont examinés par un responsable ; le dépôt ne vaut pas validation.</p>\n  <div id="tech-document-list" aria-live="polite"></div>\n  <form id="tech-document-form" enctype="multipart/form-data">\n    <label for="tech-document-category">Type de justificatif</label>\n    <select id="tech-document-category" required>\n      <option value="IDENTITY">Pièce d\'identité</option>\n      <option value="DIPLOMA">Diplôme ou attestation</option>\n    </select>\n    <label for="tech-document-file">Fichier privé</label>\n    <input id="tech-document-file" type="file" accept=".pdf,.png,.jpg,.jpeg" required>\n    <button type="submit">Transmettre pour vérification</button>\n  </form>\n</section>\n<section id="tech-training" class="panel" hidden>\n  <h2>Mon parcours de préparation</h2>\n  <p>Ces modules sont spécifiques à votre filière. Ils préparent l\'examen, mais ne remplacent pas une formation certifiante ni les contrôles d\'habilitation.</p>\n  <ol id="tech-training-list"></ol>\n</section>\n<section id="tech-exam" class="panel" hidden>\n  <h2>Examen de présélection</h2>\n  <p>Vous ne pouvez passer que l\'examen correspondant à votre candidature. Le temps est contrôlé par le serveur et ne recommence pas en actualisant la page.</p>\n  <button id="tech-exam-start" type="button">Démarrer ou reprendre mon examen</button>\n  <p id="tech-exam-progress" aria-live="polite"></p>\n  <div id="tech-exam-questions"></div>\n  <button id="tech-exam-submit" type="button" hidden>Terminer et envoyer les réponses</button>\n</section>\n<section id="tech-missions" class="panel" hidden>\n  <h2>Mes missions attribuées</h2>\n  <p>Seules les missions de votre filière et de vos tickets autorisés sont affichées.</p>\n  <div id="tech-mission-list" aria-live="polite"></div>\n</section>\n{% endif %}\n{% include "templates/includes/ss97_legal_links.html" %}\n</main>\n{% if not is_guest %}<script src="/assets/softsystem97/js/ss97_tech_os.js?v=20261206-r1" defer></script>{% endif %}\n{% endblock %}\n', 'www/ss97-tech-os.py': 'import frappe\nfrom softsystem97.portal.legal import published_links\n\n\ndef get_context(context):\n    context.no_cache = 1\n    context.is_guest = frappe.session.user == "Guest"\n    context.title = "SS97 TECH OS — Espace technicien"\n    context.ss97_legal_links = published_links()\n', 'public/js/ss97_tech_os.js': '/* SS97 TECH OS: presentation only. All authorizations are rechecked on server. */\n(() => {\n  "use strict";\n  const $ = (id) => document.getElementById(id);\n  const stateNames = {\n    APPLIED: "Candidature reçue", IN_REVIEW: "Étude du dossier",\n    EXAM_VALIDATED: "Examen validé", DOCUMENTS_VALIDATED: "Documents vérifiés",\n    CONTRACT_SIGNED: "Contrat vérifié", ACTIVE: "Habilitation active",\n    SUSPENDED: "Habilitation suspendue", REJECTED: "Candidature non retenue",\n    PENDING_APPROVAL: "Validation complémentaire", OFFERED: "Proposée",\n    ACCEPTED: "Acceptée", IN_PROGRESS: "En cours",\n    REPORT_SUBMITTED: "Rapport transmis", CLIENT_ACCEPTED: "Rapport validé par le client",\n    REWORK_PENDING_APPROVAL: "Reprise soumise à validation indépendante",\n    DECLINED: "Déclinée", CANCELLED: "Annulée", DISPUTED: "En discussion",\n  };\n  const documentStates = {MISSING: "À fournir", SUBMITTED: "En cours de contrôle",\n    VERIFIED: "Vérifié", REJECTED: "Refusé — déposer une nouvelle version"};\n  let activeExam = null;\n  let countdown = null;\n\n  async function api(method, params = {}, write = false) {\n    const url = "/api/method/softsystem97.technician_os.api." + method;\n    const options = {credentials: "same-origin"};\n    if (write) {\n      options.method = "POST";\n      options.headers = {"Content-Type": "application/json",\n        "X-Frappe-CSRF-Token": window.frappe?.csrf_token || ""};\n      options.body = JSON.stringify(params);\n    }\n    const response = await fetch(write ? url : url + "?" + new URLSearchParams(params), options);\n    const data = await response.json().catch(() => ({}));\n    if (!response.ok || data.exc || data.exc_type) {\n      throw new Error("Opération refusée : compte, habilitation ou données à vérifier.");\n    }\n    return data.message;\n  }\n\n  const status = (message) => {$("tech-status").textContent = message;};\n  function addText(parent, tag, value) {\n    const el = document.createElement(tag);\n    el.textContent = String(value);\n    parent.append(el);\n    return el;\n  }\n\n  function actionButton(parent, label, missionId, nextState) {\n    const button = document.createElement("button");\n    button.type = "button";\n    button.textContent = label;\n    button.addEventListener("click", async () => {\n      button.disabled = true;\n      try {\n        let report = "";\n        if (nextState === "REPORT_SUBMITTED") {\n          report = window.prompt("Compte rendu de l’intervention (sans mot de passe ni secret) :", "") || "";\n          if (!report.trim()) {button.disabled = false;return;}\n        }\n        await api("transition_my_mission", {mission_id: missionId, state: nextState,\n          report_summary: report}, true);\n        await refresh();\n      } catch (error) {status(error.message);button.disabled = false;}\n    });\n    parent.append(button);\n  }\n\n  function renderMissions(missions) {\n    const container = $("tech-mission-list");\n    container.replaceChildren();\n    if (!missions.length) addText(container, "p", "Aucune mission active dans votre spécialité.");\n    missions.forEach((mission) => {\n      const section = document.createElement("article");\n      section.className = "mission";\n      addText(section, "h3", "Ticket " + mission.ticket_name);\n      addText(section, "p", "État : " + (stateNames[mission.state] || "À vérifier"));\n      addText(section, "p", "Rémunération proposée : " + mission.offered_fee_eur + " EUR — aucun paiement programmé");\n      if (mission.route_instructions) addText(section, "p", "Fiche de route : " + mission.route_instructions);\n      if (mission.report_summary) addText(section, "p", "Rapport : " + mission.report_summary);\n      if (mission.state === "OFFERED") {\n        actionButton(section, "Accepter", mission.mission_id, "ACCEPTED");\n        actionButton(section, "Refuser", mission.mission_id, "DECLINED");\n      } else if (mission.state === "ACCEPTED") {\n        actionButton(section, "Commencer", mission.mission_id, "IN_PROGRESS");\n      } else if (mission.state === "IN_PROGRESS") {\n        actionButton(section, "Envoyer mon rapport", mission.mission_id, "REPORT_SUBMITTED");\n      }\n      container.append(section);\n    });\n  }\n\n  function renderDocuments(documents, profileState) {\n    const root = $("tech-document-list");\n    root.replaceChildren();\n    documents.forEach((item) => {\n      addText(root, "p", `${item.label} : ${documentStates[item.state] || "À vérifier"}`);\n    });\n    const form = $("tech-document-form");\n    const canSubmit = ["APPLIED", "IN_REVIEW", "EXAM_VALIDATED"].includes(profileState);\n    form.hidden = !canSubmit || documents.every((item) =>\n      item.state !== "MISSING" && item.state !== "REJECTED");\n  }\n  function renderTraining(modules) {\n    const root = $("tech-training-list");\n    root.replaceChildren();\n    modules.forEach((item) => {\n      const li = document.createElement("li");\n      addText(li, "strong", item.title);\n      addText(li, "p", item.objective);\n      root.append(li);\n    });\n  }\n\n  function stopCountdown() {\n    if (countdown !== null) clearInterval(countdown);\n    countdown = null;\n  }\n\n  function examProgress() {\n    if (!activeExam || activeExam.state !== "IN_PROGRESS") return;\n    const selected = Object.keys(activeExam.answers || {}).length;\n    const remaining = Math.max(0, activeExam.seconds_remaining || 0);\n    const minutes = String(Math.floor(remaining / 60)).padStart(2, "0");\n    const seconds = String(remaining % 60).padStart(2, "0");\n    $("tech-exam-progress").textContent = `${selected}/${activeExam.questions.length} réponses enregistrées · Temps restant : ${minutes}:${seconds}`;\n  }\n\n  function showExamResult(data) {\n    stopCountdown();\n    activeExam = null;\n    $("tech-exam-questions").replaceChildren();\n    $("tech-exam-submit").hidden = true;\n    $("tech-exam-start").hidden = true;\n    const label = data.state === "PASSED" ? "Seuil technique atteint" : "Examen non validé";\n    $("tech-exam-progress").textContent = `${label} : ${data.correct}/${data.total}. L\'habilitation exige toujours une validation humaine.`;\n  }\n\n  function renderExam(data) {\n    stopCountdown();\n    if (data.state !== "IN_PROGRESS") {\n      showExamResult(data);\n      return;\n    }\n    activeExam = data;\n    $("tech-exam-start").hidden = true;\n    $("tech-exam-submit").hidden = false;\n    const root = $("tech-exam-questions");\n    root.replaceChildren();\n    data.questions.forEach((question, index) => {\n      const fieldset = document.createElement("fieldset");\n      fieldset.className = "mission";\n      addText(fieldset, "legend", `${index + 1}. ${question.prompt}`);\n      Object.entries(question.options).forEach(([key, label]) => {\n        const row = document.createElement("label");\n        row.style.display = "block";\n        const input = document.createElement("input");\n        input.type = "radio";\n        input.name = "exam-" + question.id;\n        input.value = key;\n        input.checked = data.answers?.[question.id] === key;\n        input.addEventListener("change", async () => {\n          input.disabled = true;\n          try {\n            await examApi("save_answer", {attempt_id: data.attempt_id,\n              question_id: question.id, selected_option: key}, true);\n            activeExam.answers[question.id] = key;\n            examProgress();\n          } catch (error) {status(error.message);input.checked = false;}\n          finally {input.disabled = false;}\n        });\n        row.append(input, document.createTextNode(" " + key + " — " + label));\n        fieldset.append(row);\n      });\n      root.append(fieldset);\n    });\n    examProgress();\n    countdown = setInterval(() => {\n      if (!activeExam) return;\n      activeExam.seconds_remaining = Math.max(0, activeExam.seconds_remaining - 1);\n      examProgress();\n      if (activeExam.seconds_remaining === 0) {\n        stopCountdown();\n        $("tech-exam-submit").disabled = true;\n        examApi("submit_exam", {attempt_id: data.attempt_id}, true)\n          .then(showExamResult).catch((error) => status(error.message));\n      }\n    }, 1000);\n  }\n\n  async function examApi(method, params = {}, write = false) {\n    const url = "/api/method/softsystem97.technician_exams.api." + method;\n    const options = {credentials: "same-origin"};\n    if (write) {\n      options.method = "POST";\n      options.headers = {"Content-Type": "application/json",\n        "X-Frappe-CSRF-Token": window.frappe?.csrf_token || ""};\n      options.body = JSON.stringify(params);\n    }\n    const response = await fetch(write ? url : url + "?" + new URLSearchParams(params), options);\n    const data = await response.json().catch(() => ({}));\n    if (!response.ok || data.exc || data.exc_type) {\n      throw new Error("Examen indisponible ou session expirée. Contactez l\'équipe SS97.");\n    }\n    return data.message;\n  }\n\n  async function refresh() {\n    const data = await api("get_my_workspace");\n    const chosenTrack = data.profile?.track || "";\n    document.querySelector(".ss97-tech").dataset.track = chosenTrack;\n    document.querySelectorAll(".ss97-tech .track").forEach((card) => {\n      const code = card.classList.contains("l2") ? "L2"\n        : card.classList.contains("bank") ? "BANK" : "CYBER";\n      card.hidden = !!chosenTrack && code !== chosenTrack;\n    });\n    $("tech-apply").hidden = !!data.profile;\n    $("tech-profile").hidden = !data.profile;\n    $("tech-documents").hidden = !data.profile;\n    $("tech-training").hidden = !data.profile;\n    $("tech-exam").hidden = !data.profile || data.profile.state !== "IN_REVIEW";\n    $("tech-missions").hidden = !data.profile || data.profile.state !== "ACTIVE";\n    if (!data.profile) {\n      const select = $("tech-track");\n      const placeholder = document.createElement("option");\n      placeholder.value = "";\n      placeholder.textContent = "Choisir un niveau";\n      select.replaceChildren(placeholder);\n      (data.tracks || []).forEach((track) => {\n        const option = document.createElement("option");\n        option.value = track.code;\n        option.textContent = track.label;\n        select.append(option);\n      });\n      status("Vous pouvez déposer votre candidature technicien.");\n      return;\n    }\n    $("tech-track-label").textContent = data.profile.track_label;\n    $("tech-profile-state").textContent = stateNames[data.profile.state] || "Contrôle en cours";\n    $("tech-profile-help").textContent = data.profile.state === "ACTIVE"\n      ? "Votre espace professionnel est limité à cette seule spécialité."\n      : data.profile.engagement === "EMPLOYEE" && data.profile.state === "DOCUMENTS_VALIDATED"\n        ? "Vos justificatifs sont vérifiés. Votre CDD de 30 jours est en attente du service RH."\n      : "L\'équipe SS97 vérifie les étapes nécessaires avant toute activation.";\n    const universe = $("tech-universe-link");\n    const urls = {L2: "/ss97-tech-n2", BANK: "/ss97-tech-banque", CYBER: "/ss97-tech-cyber"};\n    universe.hidden = data.profile.state !== "ACTIVE" || !urls[data.profile.track];\n    if (!universe.hidden) {\n      universe.href = urls[data.profile.track];\n      universe.textContent = "Ouvrir mon espace " + data.profile.track_label;\n    }\n    renderMissions(data.missions || []);\n    renderDocuments(data.documents || [], data.profile.state);\n    renderTraining(data.training || []);\n    status("Espace personnel chargé.");\n  }\n\n  $("tech-document-form").addEventListener("submit", async (event) => {\n    event.preventDefault();\n    const button = event.target.querySelector("button");\n    const file = $("tech-document-file").files?.[0];\n    if (!file || file.size === 0 || file.size > 8 * 1024 * 1024) {\n      status("Choisissez un fichier PDF, JPG ou PNG de 8 Mo maximum.");\n      return;\n    }\n    button.disabled = true;\n    try {\n      const form = new FormData();\n      form.append("file", file);\n      form.append("is_private", "1");\n      const upload = await fetch("/api/method/upload_file", {\n        method: "POST", credentials: "same-origin",\n        headers: {"X-Frappe-CSRF-Token": window.frappe?.csrf_token || ""},\n        body: form,\n      });\n      const payload = await upload.json().catch(() => ({}));\n      if (!upload.ok || !payload.message?.name) throw new Error("Envoi privé impossible.");\n      await api("submit_private_document", {\n        category: $("tech-document-category").value,\n        file_id: payload.message.name,\n      }, true);\n      $("tech-document-file").value = "";\n      await refresh();\n      status("Justificatif reçu et transmis pour vérification humaine.");\n    } catch (error) {status("Document non enregistré : " + error.message);}\n    finally {button.disabled = false;}\n  });\n\n  $("tech-apply-form").addEventListener("submit", async (event) => {\n    event.preventDefault();\n    const button = event.target.querySelector("button");\n    button.disabled = true;\n    try {\n      await api("apply", {track: $("tech-track").value, engagement: $("tech-engagement").value}, true);\n      await refresh();\n    }\n    catch (error) {status(error.message);}\n    finally {button.disabled = false;}\n  });\n  $("tech-exam-start").addEventListener("click", async () => {\n    const button = $("tech-exam-start");\n    button.disabled = true;\n    try {\n      const catalog = await examApi("get_catalog");\n      if (!catalog.tracks || catalog.tracks.length !== 1) {\n        throw new Error("Votre examen n\'est pas encore autorisé.");\n      }\n      const data = await examApi("start_exam", {track: catalog.tracks[0].code}, true);\n      renderExam(data);\n    } catch (error) {status(error.message);}\n    finally {button.disabled = false;}\n  });\n  $("tech-exam-submit").addEventListener("click", async () => {\n    if (!activeExam || !window.confirm("Terminer cet examen et transmettre les réponses ?")) return;\n    const button = $("tech-exam-submit");\n    button.disabled = true;\n    try {\n      const result = await examApi("submit_exam", {attempt_id: activeExam.attempt_id}, true);\n      showExamResult(result);\n    } catch (error) {status(error.message);button.disabled = false;}\n  });\n  refresh().catch((error) => status(error.message));\n})();\n', 'templates/includes/ss97_legal_links.html': '{% if ss97_legal_links %}\n<nav aria-label="Informations légales">\n  <ul>\n  {% for route, title in ss97_legal_links %}\n    <li><a href="/{{ route }}">{{ title }}</a></li>\n  {% endfor %}\n  </ul>\n</nav>\n{% endif %}\n', 'portal/legal.py': '"""Expose only legal pages published through the ERPNext Desk."""\n\nimport frappe\n\n\nPAGES = (\n    ("ss97-mentions-legales", "Mentions légales"),\n    ("ss97-confidentialite", "Confidentialité"),\n    ("ss97-cgu", "Conditions générales d’utilisation"),\n)\n\n\ndef published_links():\n    if frappe.conf.get("ss97_legal_pages_approved") is not True:\n        return []\n    routes = frappe.get_all(\n        "Web Page", filters={"route": ["in", [route for route, _ in PAGES]], "published": 1},\n        pluck="route",\n    )\n    return [(route, title) for route, title in PAGES if route in routes]\n'}
def consent(logic,out):
    pairs=[
        ('CREATED','CLIENT_READY',True),('CLIENT_READY','CLIENT_APPROVED',True),
        ('CLIENT_READY','DECLINED',True),('CLIENT_APPROVED','ENDED',True),
        ('CREATED','EXPIRED',True),('CLIENT_READY','EXPIRED',True),('CLIENT_APPROVED','EXPIRED',True),
        ('CREATED','CLIENT_APPROVED',False),('CLIENT_APPROVED','ACTIVE',False),
        ('DECLINED','ACTIVE',False),('DECLINED','CLIENT_READY',False),
        ('ENDED','CLIENT_APPROVED',False),('EXPIRED','CLIENT_READY',False)]
    failed=[a+' → '+b for a,b,want in pairs if bool(logic.can_transition(a,b))!=want]
    start=datetime(2026,1,1,12)
    if logic.assistance_window_end(start)!=start+timedelta(minutes=60):failed.append('Durée invitation')
    total=len(pairs)+1
    out['Règles locales validées']=f'{total-len(failed)}/{total}'
    if failed:
        out['Écarts par rapport à la version du dépôt']=', '.join(failed)
        raise ValueError('Écarts')
import random,http.client,hashlib
from datetime import datetime,timedelta
def bank(rules):
    rng=random.SystemRandom()
    templates={
    'L2':[
    ('Un parc contient {} postes avec chacun {} Gio de RAM. Total en Gio ?',0),
    ('Une sauvegarde de {} Go est copiée à {} Go/min. Durée en minutes à débit constant ?',1),
    ('Un disque de {} Go contient {} Go de fichiers. Espace libre en Go ?',2),
    ('{} agences reçoivent chacune {} imprimantes. Combien installer au total ?',0),
    ('{} postes sont répartis également sur {} commutateurs. Combien par commutateur ?',1)],
    'BANK':[
    ('{} lots contiennent chacun {} virements. Combien de virements contrôler ?',0),
    ('Sur {} écritures attendues, {} sont rapprochées. Combien restent à rapprocher ?',2),
    ('Un traitement de {} opérations tourne à {} opérations par seconde. Durée en secondes ?',1),
    ('{} agences émettent chacune {} fichiers de compensation. Nombre total de fichiers ?',0),
    ('{} centimes sont répartis également sur {} opérations. Montant unitaire en centimes ?',1),
    ('Un flux de {} lignes contient {} doublons à exclure. Nombre de lignes conservées ?',2)],
    'CYBER':[
    ('{} serveurs produisent chacun {} événements par minute. Débit global en événements par minute ?',0),
    ('Sur {} postes, {} sont couverts par la politique de mise à jour. Combien restent hors couverture ?',2),
    ('{} Go de journaux sont archivés à {} Go par heure. Durée en heures ?',1),
    ('{} sites conservent chacun {} copies isolées. Nombre total de copies ?',0),
    ('{} alertes sont distribuées équitablement à {} analystes. Combien par analyste ?',1),
    ('Sur {} comptes contrôlés, {} ont activé le second facteur. Combien restent à équiper ?',2),
    ('Un service a un objectif de reprise de {} minutes. Après {} minutes, quel délai reste-t-il en minutes ?',2),
    ('Chaque jour génère {} Go de journaux. Quel volume en Go sur {} jours sans compression ?',0)]}
    result=[]
    for track,count in [('L2',20),('BANK',30),('CYBER',40)]:
        check=rules.track_for(track)
        require(check.question_count==count,'Format local différent')
        items=[]
        for i in range(count):
            pattern,kind=templates[track][i%len(templates[track])]
            a=10+i*3+rng.randrange(3)
            b=rng.randint(2,8)
            prompt=pattern.format(a*b if kind==1 else a,b)
            value=[a*b,a,a-b][kind]
            opts=[str(value+j) for j in [0,-1,1,2]]
            rng.shuffle(opts)
            options=json.dumps(dict(zip('ABCD',opts)))
            key='ABCD'[opts.index(str(value))]
            category='SS97 DEMO calcul '+track
            parsed=rules.validate_question(prompt,options,key,category)
            items.append(dict(id=str(i),prompt=prompt,options=parsed,correct_option=key,critical=False))
            result.append(dict(track=track,prompt=prompt,options_json=options,correct_option=key,is_active=0,critical=0,category=category))
        require(len(set(q['prompt'] for q in items))==count,'Doublon')
        require(not rules.grade(track,items,{})['passed'],'Notation vide incorrecte')
        require(rules.grade(track,items,{q['id']:q['correct_option'] for q in items})['correct']==count,'Notation incorrecte')
        require(all('correct_option' not in q for q in rules.public_questions(items)),'Corrigé visible')
    return result
def stage(f):
    from softsystem97.technician_exams import rules
    parent=ROOT/SITE/'private'
    target=parent/'ss97-kit-test-v1'
    if target.exists():
        require(not target.is_symlink() and (target/'manifest.json').is_file(),'Kit existant incomplet')
        expected=json.loads((target/'manifest.json').read_text())
        require(set(expected)==set(UI)|{'simulations.json'},'Contenu du kit différent')
        for k,v in expected.items():require(hashlib.sha256((target/k).read_bytes()).hexdigest()==v,'Kit modifié, conservé')
        bank(rules)
        print('Kit privé déjà présent, aucun doublon')
    else:
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            d=Path(tmp)/'kit';d.mkdir()
            files=dict(UI)
            files['simulations.json']=json.dumps(bank(rules),ensure_ascii=False,indent=2)
            manifest={}
            for k,v in files.items():
                p=d/k;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(v,encoding='utf-8')
                manifest[k]=hashlib.sha256(p.read_bytes()).hexdigest()
            (d/'manifest.json').write_text(json.dumps(manifest))
            d.rename(target)
    print('Interface préparée hors ligne et 90 exercices de calcul simulés, non importés',target)
def tickets(f):
    n=f.db.sql("""SELECT COUNT(*),COUNT(DISTINCT t.reference_name) FROM tabToDo t JOIN tabIssue i ON i.name=t.reference_name LEFT JOIN tabUser u ON u.name=t.allocated_to WHERE t.reference_type='Issue' AND t.status='Open' AND (i.status IN ('Closed','Resolved') OR COALESCE(u.enabled,0)=0)""")[0]
    print('Affectations à revoir',n[0],'tickets concernés',n[1])
def remote(f):
    from softsystem97.remote import logic
    out={}
    consent(logic,out)
    print('Règles assistance',out['Règles locales validées'],'aucune connexion lancée')
def fleet(f):
    c=http.client.HTTPConnection('127.0.0.1',8000,timeout=4)
    try:
        c.request('GET','/ss97-auto35',headers={'Host':SITE+':8000'})
        r=c.getresponse()
        print('Démo automobile HTTP',r.status)
        require(r.status==200 and r.getheader('X-SS97-Pilot')=='35','Pilote non confirmé')
    finally:c.close()
def grouped(f,folder):
    require('System Manager' in f.get_roles(f.session.user),'Responsable requis')
    errors=0
    for name,fn in [('kit',stage),('tickets',tickets),('assistance',remote),('auto',fleet),('comptes',lambda f:run(f,folder))]:
        print('---',name)
        try:fn(f)
        except Exception as e:
            errors+=1
            (folder/(name+'.log')).write_text(traceback.format_exc())
            print(name,'à revoir',type(e).__name__,str(e)[:100] if traceback.extract_tb(e.__traceback__)[-1].name=='require' else 'journal privé')
        finally:f.db.rollback()
    print('Blocs en erreur',errors,'| aucune publication ni ouverture des examens')
    return int(bool(errors))

def main():
    os.umask(0o077)
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        require(f.local.site==SITE and f.conf.get('db_host') in (None,'','localhost','127.0.0.1','::1') and f.db.sql('SELECT DATABASE()')[0][0]==f.conf.db_name,'Site incorrect')
        for p in ROOT.glob('*/site_config.json'):
            if p.parent.name!=SITE:require(json.loads(p.read_bytes()).get('db_name')!=f.conf.db_name,'Base partagée')
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix="groupe97-"))
        print('Dossier privé',folder)
        try:return grouped(f,folder)
        except Exception as e:
            f.db.rollback()
            (folder/'incident.log').write_text(traceback.format_exc())
            print('Arrêt',type(e).__name__,str(e)[:110] if type(e)==ValueError and e.__traceback__ and traceback.extract_tb(e.__traceback__)[-1].name=='require' else 'Voir incident.log')
            print('Origine',[(Path(x.filename).name,x.name,x.lineno) for x in traceback.extract_tb(e.__traceback__)[-8:]])
            return 1
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
