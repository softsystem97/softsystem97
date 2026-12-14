(function () {
'use strict';
const $ = id => document.getElementById(id);
if (!$('academy-lessons')) return;
const prefix = 'softsystem97.technician_exams.api.';
const lessons = {
fr: [
 ['N2 — Informatique généraliste','Diagnostic : identifier le symptôme, vérifier les câbles et la connectivité, consulter les journaux, sauvegarder avant modification.','Avant de modifier un poste client, que faut-il faire ?','Sauvegarder et obtenir l’autorisation','Désactiver toutes les protections'],
 ['N3 — Informatique bancaire','Confidentialité : limiter les droits, contrôler les changements, isoler les données financières, documenter les incidents sans copier de données client.','Comment intervenir sur des données bancaires ?','Avec des droits minimaux et une autorisation','En utilisant un compte administrateur partagé'],
 ['N4 — Cybersécurité','Réponse aux incidents : identifier, isoler selon procédure autorisée, conserver les preuves, restaurer et vérifier.','Que faire devant un incident suspect ?','Alerter et préserver les preuves','Effacer immédiatement les journaux']
],
en: [
 ['N2 — IT support','Identify symptoms, check connections, review logs and back up before changes.','Before changing a client computer?','Back up and obtain authorization','Disable all safeguards'],
 ['N3 — Banking IT','Use least privilege, controlled changes and protect financial data.','How should banking data be handled?','With minimal rights and authorization','With a shared admin account'],
 ['N4 — Cybersecurity','Identify incidents, contain under approved procedures, preserve evidence and verify recovery.','What should you do for a suspected incident?','Report and preserve evidence','Erase logs immediately']
],
es: [
 ['N2 — Soporte informático','Identificar síntomas, verificar conexiones, revisar registros y hacer copias antes de cambios.','¿Antes de modificar un equipo?','Hacer una copia y obtener autorización','Desactivar todas las protecciones'],
 ['N3 — Informática bancaria','Aplicar privilegios mínimos, controlar cambios y proteger datos financieros.','¿Cómo tratar datos bancarios?','Con permisos mínimos y autorización','Con una cuenta administrativa compartida'],
 ['N4 — Ciberseguridad','Identificar incidentes, contener según el procedimiento, conservar pruebas y verificar la recuperación.','¿Qué hacer ante un incidente sospechoso?','Notificar y conservar pruebas','Borrar los registros inmediatamente']
],
ht: [
 ['N2 — Sipò enfòmatik','Idantifye pwoblèm nan, verifye koneksyon yo, tcheke jounal yo epi fè sovgad anvan chanjman.','Anvan ou modifye òdinatè yon kliyan?','Fè sovgad epi jwenn otorizasyon','Dezaktive tout pwoteksyon'],
 ['N3 — Enfòmatik bankè','Bay sèlman dwa ki nesesè, kontwole chanjman epi pwoteje done finansye.','Kijan pou trete done bankè?','Avèk dwa minimòm ak otorizasyon','Avèk yon kont administratè pataje'],
 ['N4 — Sekirite enfòmatik','Idantifye ensidan, izole dapre pwosedi, konsève prèv epi verifye restorasyon.','Kisa pou fè si ou sispèk yon ensidan?','Rapòte epi konsève prèv','Efase jounal yo touswit']
]};
const extraLessons={"fr":[["N2 · Réseaux","Vérifier IP, passerelle, DNS et l'étendue de la panne.","Le nom échoue mais l'IP répond : vérifier ?","DNS","Imprimante"],["N2 · Sauvegardes","Prévoir une sauvegarde et tester la restauration avant les changements risqués.","Comment valider une sauvegarde ?","Tester la restauration","Vérifier uniquement sa taille"],["N3 · Accès","Utiliser des comptes nominatifs et limiter les droits à la mission.","Quel compte utiliser ?","Compte nominatif autorisé","Compte partagé"],["N3 · Continuité","Prévoir une fenêtre de maintenance, un retour arrière et une validation métier.","Avant une modification critique ?","Valider le plan de retour arrière","Improviser en production"],["N4 · Détection","Corréler les journaux, préserver les preuves et vérifier les alertes.","Que faire d'une alerte incertaine ?","Vérifier les traces","Effacer les traces"],["N4 · Durcissement","Limiter les services exposés et appliquer les correctifs approuvés.","Comment réduire la surface d'attaque ?","Limiter les services inutiles après validation","Ouvrir tous les ports"]],"en":[["N2 · Networks","Check IP, gateway, DNS and outage scope.","Name fails but IP works: check what?","DNS","Printer"],["N2 · Backups","Back up and test restoration before risky changes.","How to verify a backup?","Test restoration","Only check size"],["N3 · Access","Use named accounts and least privilege.","Which account?","Authorized named account","Shared account"],["N3 · Continuity","Plan maintenance, rollback and business checks.","Before a critical change?","Approve rollback plan","Improvise in production"],["N4 · Detection","Correlate logs, preserve evidence and validate alerts.","An uncertain alert?","Verify evidence","Erase evidence"],["N4 · Hardening","Reduce exposed services and apply approved patches.","Reduce attack surface?","Disable unnecessary services after approval","Open every port"]],"es":[["N2 · Redes","Comprobar IP, puerta de enlace, DNS y alcance de la falla.","Falla el nombre pero funciona la IP: ¿qué revisar?","DNS","Impresora"],["N2 · Copias","Hacer copias y probar restauración antes de cambios riesgosos.","¿Cómo validar una copia?","Probar restauración","Solo mirar tamaño"],["N3 · Acceso","Usar cuentas nominativas y privilegios mínimos.","¿Qué cuenta usar?","Cuenta nominativa autorizada","Cuenta compartida"],["N3 · Continuidad","Planificar mantenimiento, reversión y controles de negocio.","¿Antes de un cambio crítico?","Aprobar plan de reversión","Improvisar en producción"],["N4 · Detección","Correlacionar registros, preservar pruebas y validar alertas.","¿Una alerta incierta?","Verificar evidencias","Borrar evidencias"],["N4 · Bastionado","Reducir servicios expuestos y aplicar parches aprobados.","¿Reducir superficie de ataque?","Desactivar servicios innecesarios con autorización","Abrir todos los puertos"]],"ht":[["N2 · Rezo","Verifye IP, pòtay, DNS ak limit pann nan.","Non an pa mache men IP a mache: kisa pou verifye?","DNS","Enprimant"],["N2 · Sovgad","Fè sovgad epi teste restorasyon anvan chanjman ki gen risk.","Kijan pou verifye sovgad?","Teste restorasyon","Gade gwosè sèlman"],["N3 · Aksè","Itilize kont pèsonèl ak dwa minimòm.","Ki kont pou itilize?","Kont pèsonèl otorize","Kont pataje"],["N3 · Kontinite","Planifye antretyen, retou ak verifikasyon operasyon.","Anvan chanjman kritik?","Valide plan retou","Enpwovize nan pwodiksyon"],["N4 · Deteksyon","Konpare jounal, konsève prèv epi verifye alèt.","Si alèt la pa sèten?","Verifye prèv","Efase prèv"],["N4 · Ranfòsman","Limite sèvis ekspoze epi aplike koreksyon otorize.","Kijan pou diminye sifas atak?","Fèmen sèvis initil apre otorizasyon","Louvri tout pò"]]};
for(const lang of Object.keys(lessons)){const a=lessons[lang],b=extraLessons[lang];lessons[lang]=[a[0],...b.slice(0,2),a[1],...b.slice(2,4),a[2],...b.slice(4,6)];}
const feedback={fr:['Correct.','Réessayez.'],en:['Correct.','Try again.'],es:['Correcto.','Inténtalo otra vez.'],ht:['Kòrèk.','Eseye ankò.']};
function element(tag,text,parent){const node=document.createElement(tag);if(text!=null)node.textContent=text;if(parent)parent.appendChild(node);return node;}
function renderLessons(){
 const lang=$('academy-lang').value;const root=$('academy-lessons');root.replaceChildren();
 for(const [title,body,question,right,wrong] of lessons[lang]||lessons.fr){
  const card=element('article',null,root);element('h2',title,card);element('p',body,card);element('p',question,card);
  const status=element('p','',card);status.setAttribute('role','status');
  for(const [label,ok] of (Math.random()<.5?[[right,true],[wrong,false]]:[[wrong,false],[right,true]])){
   const button=element('button',label,card);button.type='button';button.onclick=()=>{status.textContent=feedback[lang][ok?0:1];};
  }
 }
}
$('academy-lang').addEventListener('change',renderLessons);renderLessons();
const catalog=$('academy-catalog');if(!catalog)return;
let attempt=null,busy=false,timer=null,deadline=0;
const status=msg=>{$('academy-status').textContent=msg;};
function rpc(method,args={},type='GET'){
 return new Promise((resolve,reject)=>{
  if(!window.frappe||typeof window.frappe.call!=='function'){reject(Error('Service Frappe indisponible.'));return;}
  window.frappe.call({method:prefix+method,args,type,callback:r=>{if(r.exc||r.message==null)reject(Error('Service indisponible.'));else resolve(r.message);},error:()=>reject(Error('Opération refusée ou service indisponible.'))});
 });
}
function lock(on){busy=on;document.querySelectorAll('#academy-attempt input,#academy-attempt button,#academy-catalog button').forEach(b=>{b.disabled=on;});}
function stopClock(){if(timer!==null)clearInterval(timer);timer=null;}
function showResult(data){stopClock();attempt=null;$('academy-attempt').hidden=true;status(data.state+' — '+(data.correct||0)+' / '+(data.total||0)+' — résultat provisoire, validation humaine obligatoire.');}
function clock(){const remain=Math.max(0,Math.ceil((deadline-Date.now())/1000));$('academy-time').textContent=Math.floor(remain/60)+':'+String(remain%60).padStart(2,'0');if(!remain){stopClock();status('Temps écoulé. Validez pour obtenir le résultat serveur.');$('academy-questions').querySelectorAll('input').forEach(x=>x.disabled=true);}}
function showAttempt(data){
 if(data.state!=='IN_PROGRESS'&&data.state!=='TIME_UP'){showResult(data);return;}
 attempt=data.attempt_id;$('academy-attempt').hidden=false;const root=$('academy-questions');root.replaceChildren();
 for(const q of data.questions||[]){
  const group=element('fieldset',null,root);element('legend',q.prompt,group);
  for(const [key,value] of Object.entries(q.options)){
   const label=element('label',null,group);const radio=element('input',null,label);radio.type='radio';radio.name='q-'+q.id;radio.value=key;radio.checked=(data.answers||{})[q.id]===key;label.appendChild(document.createTextNode(' '+value));
   radio.addEventListener('change',async()=>{if(busy)return;lock(true);try{const r=await rpc('save_answer',{attempt_id:attempt,question_id:q.id,selected_option:key},'POST');if(r.state){showResult(r);return;}if(!r.saved)throw Error('Réponse non confirmée.');deadline=Date.now()+r.seconds_remaining*1000;status('Réponse enregistrée.');}catch(e){status('Réponse non confirmée. Rechargement de la session.');try{showAttempt(await rpc('get_exam',{attempt_id:attempt}));}catch(_){root.replaceChildren();status('Session indisponible. Rechargez la page et reprenez votre examen.');}}finally{lock(false);if(attempt)clock();}});
  }
 }
 deadline=Date.now()+(data.seconds_remaining||0)*1000;stopClock();clock();if(deadline>Date.now())timer=setInterval(clock,1000);
}
$('academy-submit').addEventListener('click',async()=>{if(!attempt||busy)return;if(!window.confirm('Valider définitivement cet examen ?'))return;lock(true);try{showResult(await rpc('submit_exam',{attempt_id:attempt},'POST'));}catch(e){status(e.message);}finally{lock(false);}});
async function boot(){try{const data=await rpc('get_catalog');if(!data.tracks.length){status('Aucun examen disponible pour votre dossier actuellement.');return;}
 for(const track of data.tracks){const card=element('article',null,catalog);element('h3',track.label,card);element('p',track.question_count+' questions · '+track.minutes+' min · seuil '+track.required_correct,card);const b=element('button','Démarrer / reprendre',card);b.type='button';b.onclick=async()=>{if(busy)return;if(attempt){status('Un examen est déjà ouvert.');return;}if(!window.confirm('Démarrer ou reprendre la tentative ?'))return;lock(true);try{showAttempt(await rpc('start_exam',{track:track.code},'POST'));}catch(e){status(e.message);}finally{lock(false);if(attempt)clock();}};}
 }catch(e){status(e.message+' La formation préparatoire reste accessible.');}}
if(window.frappe&&typeof window.frappe.ready==='function')window.frappe.ready(boot);else window.addEventListener('load',boot,{once:true});
})();
