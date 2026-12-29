(() => {
  const route=location.pathname.replace(/\/$/,'');
  if(!['/abonnements','/comparateur','/ss97-abo-checkout','/forfaits',
    '/espace-client/abonnements-contenu','/espace-client/abonnements'].includes(route)) return;
  const byId=id=>document.getElementById(id);
  function node(tag,text,cls){
    const el=document.createElement(tag);
    if(text!=null) el.textContent=text;
    if(cls) el.className=cls;
    return el;
  }
  function link(label,url) {
    const a=node('a',label,'btn btn-v'); a.href=url; return a;
  }
  const login=()=>link('Me connecter','/login?redirect-to='+encodeURIComponent(route+location.search));
  async function call(args,privateCall=false){
    const path='/api/method/'+(privateCall?'ss97_commercial_api':'ss97_commercial_catalog');
    const data=new URLSearchParams(args);
    const options={credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(16000)};
    if(privateCall){
      const token=window.frappe?.csrf_token;
      if(!token || token==='None') throw Error('Session à renouveler');
      Object.assign(options,{method:'POST',headers:{'X-Frappe-CSRF-Token':token},body:data});
    }
    const res=await fetch(path+(privateCall?'':'?'+data),options);
    if(!res.ok) throw Error('Requête refusée');
    const payload=(await res.json()).message;
    if(!payload) throw Error('Réponse incomplète');
    return payload;
  }
  let pending=false;
  const requests=new Map();
  async function choose(p,msg){
    if(pending) return;
    if(!window.frappe?.session?.user || frappe.session.user==='Guest'){
      msg.replaceChildren(login());return;
    }
    msg.replaceChildren(node('p','Simulation Stripe TEST uniquement. Aucun paiement réel.'),
      link('Conditions générales','/conditions-generales'),link('Confidentialité','/politique-confidentialite'));
    const label=node('label'), box=node('input'); box.type='checkbox';
    label.append(box,' J’accepte le traitement de mes données pour cet essai.');
    const go=node('button','Continuer vers Stripe TEST · '+p.title,'btn btn-v');
    go.type='button';go.disabled=true;
    box.onchange=()=>{go.disabled=!box.checked;};
    msg.append(node('br'),label,node('br'),go);msg.scrollIntoView({block:'center'});
    go.onclick=async()=>{
      if(pending||!box.checked) return;
      pending=true;go.disabled=true;
      try{
        if(!requests.has(p.code)) requests.set(p.code,crypto.randomUUID());
        const r=await call({action:'create_subscription_checkout',plan_code:p.code,
          request_id:requests.get(p.code),gdpr_consent:1},true);
        if(r.error==='active_subscription_exists'){
          msg.replaceChildren(link('Gérer mon abonnement','/espace-client/abonnements-contenu'));return;
        }
        if(!r.ok||!r.checkout_url) throw Error();
        const url=new URL(r.checkout_url);
        if(url.origin!=='https://buy.stripe.com'||!url.pathname.startsWith('/test_')||
          url.username||url.password) throw Error();
        location.assign(url.href);
      }catch{msg.replaceChildren(node('p','Souscription indisponible. Vérifiez votre espace avant de réessayer.'),login());}
      finally{pending=false;}
    };
  }
  async function run(){
    const account=byId('ss97-account');
    if(account){
      const status=account.querySelector('p');
      if(!window.frappe?.session?.user||frappe.session.user==='Guest'){
        status.replaceChildren(login());return;
      }
      try{
        const r=await call({action:'state'},true);
        if(typeof r.has_active_subscription!=='boolean') throw Error();
        status.textContent=r.has_active_subscription?'Abonnement actif confirmé par le serveur.':'Aucun abonnement actif confirmé.';
        account.append(link('Voir les forfaits','/abonnements'));
        if(r.has_active_subscription) account.append(node('p','Précisez le forfait souhaité dans votre ticket. Le contrat reste inchangé pendant la demande.'),link('Demander un changement','/ouvrir-ticket/new'));
      }catch{status.replaceChildren('État indisponible. ',login());}
      return;
    }
    const list=byId('plans'), table=byId('compare');
    if(!list) return;
    const msg=byId('msg')||node('div');
    if(!msg.parentNode) list.before(msg);
    msg.setAttribute('role','status');
    try{
      const data=await call({action:'plans'});
      if(!data.ok||!Array.isArray(data.plans)||!data.plans.length) throw Error();
      const cards=[], rows=[];
      for(const p of data.plans){
        if(!p.code||!p.title||p.currency!=='EUR'||!(Number(p.price)>0)) throw Error();
        const price=Number(p.price).toLocaleString('fr-FR',{style:'currency',currency:'EUR'})+' HT';
        const card=node('article',null,'card plan-card'), ul=node('ul'), row=node('tr');
        for(const x of p.benefits||[]) ul.append(node('li',x));
        const button=()=>{
          const b=node('button','Choisir '+p.title+' · TEST','btn btn-v');
          b.type='button';b.onclick=()=>choose(p,msg);return b;
        };
        card.append(node('h2',p.title),node('p',p.description),node('p',price+' / '+p.period,'price'),ul,button());
        cards.push(card);
        for(const x of [p.title,price,p.period,p.priority,p.intervention_limit||'Selon contrat',(p.benefits||[]).join(' · ')]) row.append(node('td',x));
        const td=node('td');td.append(button());row.append(td);rows.push(row);
      }
      list.replaceChildren(...cards);table?.replaceChildren(...rows);
      msg.textContent='Simulation Stripe TEST. Aucun débit réel.';
    }catch{list.replaceChildren(node('p','Catalogue indisponible. Réessayez dans quelques instants.'),link('Réessayer',route));}
  }
  if(document.readyState==='complete') run(); else window.addEventListener('load',run,{once:true});
})();
(() => {
  if (location.pathname.replace(/\/$/,'') !== '/suivre-mon-ticket') return;
  const ref = new URLSearchParams(location.search).get('ref');
  if (!/^SS97-TKT-[A-Z0-9]+$/.test(ref||'')) return;
  function show(){
    const area=document.querySelector('main')||document.querySelector('.page-content');
    if (!area || document.getElementById('ss97-help-link')) return;
    const link=document.createElement('a');
    link.id='ss97-help-link'; link.className='btn btn-primary my-3';
    link.href='/assistance-ticket?ticket='+encodeURIComponent(ref);
    link.textContent='Demander une assistance pour '+ref;
    area.prepend(link);
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',show,{once:true});
  else show();
})();
