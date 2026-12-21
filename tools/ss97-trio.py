"""Site de test SS97 : profils APPLIED, revue des affectations et tests HTTP."""
import collections, http.client, json, os, sys, tempfile
from pathlib import Path
from datetime import datetime
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'
SITES=ROOT/'sites'
def probe_http(port,path):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
    try:
        c.request('GET',path,headers={'Host':f'{SITE}:{port}'})
        r=c.getresponse()
        return r.status,r.read(3000000),r.getheader('X-SS97-Pilot')
    except (OSError,http.client.HTTPException):return 0,b'',None
    finally:c.close()
def pilot():
    for port in (8000,8035):
        if probe_http(port,'/ss97-auto35')[2]=='35':return port

import unicodedata,traceback,html,re
from uuid import uuid4
def mode_for(text):
    v=unicodedata.normalize("NFKD",text or "").encode("ascii","ignore").decode().lower()
    v=re.sub(r"[^a-z0-9]+"," ",v).strip()
    if v in {"freelance","independant","independante","travailleur independant","prestataire independant","contrat freelance","auto entrepreneur","micro entrepreneur","prestation freelance","freelance independant","technicien independant","technicien freelance","prestataire freelance"}:return "FREELANCE"
    if v in {"employee","salarie","salariee","cdi","cdd","contrat de travail","contrat de travail cdi","contrat de travail cdd","contrat cdi","contrat cdd","salarie cdi","salarie cdd","contrat a duree determinee","contrat a duree indeterminee"}:return "EMPLOYEE"
    return None
def restrict(f):
    check(f.local.site==SITE and f.db.sql('SELECT DATABASE()')[0][0]==f.conf.db_name,"Site différent")
    check(f.conf.get("db_host") in (None,"","localhost","127.0.0.1","::1"),"Base non locale")
    for p in SITES.glob("*/site_config.json"):
        if p.parent.name!=SITE:
            check(json.loads(p.read_text()).get("db_name")!=f.conf.db_name,"Base partagée")
A="SS97 Technician Application"
P="SS97 Technician Profile"
E="SS97 Technician OS Event"
def check(ok,msg):
    if not ok: raise ValueError(msg)
def single(d,keys):
    vals={str(d.get(k) or "").strip().lower() for k in keys}
    vals.discard("")
    return next(iter(vals)) if len(vals)==1 else ""
def run(f,folder,report):
    db=f.db
    s=SITE
    root=SITES
    restrict(f)
    n=db.sql("SELECT COUNT(*) FROM tabToDo t JOIN tabIssue i ON i.name=t.reference_name WHERE t.reference_type='Issue' AND t.status='Open' AND i.status='Closed'")[0][0]
    print("Affectations ouvertes sur tickets fermés",n)
    meta=f.get_meta(A)
    keys={x.fieldname for x in meta.fields}
    links=["portal_user"]
    emails=["email_id"]
    tracks=["technician_type"]
    types=["contract_type"]
    fields=sorted(keys.intersection(links+emails+tracks+types+["recruitment_status","technician_active"]))
    print("Champs reconnus",fields)
    rows=f.get_all(A,fields=["name"]+fields,limit_page_length=0)
    count=collections.Counter()
    contracts=collections.Counter()
    relevant={}
    report["candidatures"]=relevant
    review=[]
    pool=[]
    users=collections.Counter()
    def note(d,msg):
        relevant[d["name"]]["suite"]=msg
        count[msg]+=1
        review.append([d["name"],msg])
    for d in rows:
        u=single(d,links)
        mail=single(d,emails)
        for key in {str(d.get(k) or "").strip().lower() for k in links+emails}-{""}: users[key]+=1
        a=d.get("recruitment_status")=="Technicien actif"
        b=str(d.get("technician_active"))=="1"
        if not (a or b): continue
        relevant[d["name"]]={"contrat":d.get("contract_type") or "vide","filière":d.get("technician_type") or "vide","suite":"À vérifier"}
        if a and b:
            val=single(d,types)
            contracts[mode_for(val) or ("non reconnu" if val else "vide")]+=1
        if a!=b: note(d,"Statuts divergents");continue
        if not u: note(d,"portal_user vide");continue
        if not mail: note(d,"email_id vide");continue
        track={"standard":"L2","banque":"BANK","n2":"L2","l2":"L2","n3":"BANK","bank":"BANK","n4":"CYBER","cyber":"CYBER"}.get(single(d,tracks))
        mode=mode_for(single(d,types))
        if not track: note(d,"Spécialité à préciser");continue
        if not mode: note(d,"Contrat à préciser");continue
        pool.append((u,d,track,mode))
    print("Dossiers",len(rows),"| Profils avant",db.count(P))

    print("Dossier privé",folder)
    plan=[]
    for u,d,t,m in sorted(pool,key=lambda x:x[0]):
        if users[u]!=1 or users[single(d,emails)]!=1: note(d,"Doublon");continue
        acc=db.get_value("User",u,["name","email","enabled","user_type"],as_dict=True,for_update=True)
        if not acc or not acc.enabled or acc.user_type!="Website User" :
            note(d,"Compte web à vérifier");continue
        if (acc.email or "").strip().lower()!=single(d,emails) or acc.name.lower()!=u:
            note(d,"Compte et adresse discordants");continue
        u=acc.name
        if db.get_value(P,{"candidate_user":u},"name",for_update=True): note(d,"Profil existant");continue
        if set(f.get_roles(u))-{"All","Guest","Website User","Candidat SS97"}:
            note(d,"Rôles à vérifier");continue
        if not db.table_exists(E): note(d,"Journal technique absent");continue
        current=db.get_value(A,d["name"],["name"]+fields,as_dict=True,for_update=True)
        check(current==d,"Candidature modifiée")
        plan.append((d["name"],u,t,m,str(uuid4())))
    check(len(plan)<=5,"Plus de cinq dossiers éligibles, vérification nécessaire")
    (folder/"plan.json").write_text(json.dumps({"revue":review,"creation":plan},ensure_ascii=False,indent=2))
    print("Contrats des dossiers concordants",dict(contracts))
    print("Revue",dict(count),"| Créations prévues",len(plan))
    f.flags.mute_emails=True
    for ref,u,t,m,pid in plan:
        doc=f.get_doc(dict(doctype=P,profile_id=pid,candidate_user=u,track=t,engagement=m,state="APPLIED",applied_at=f.utils.now_datetime())).insert()
        f.get_doc(dict(doctype=E,event_id=str(uuid4()),entity_type="PROFILE",entity_id=doc.name,action="APPLIED",actor=f.session.user,occurred_at=f.utils.now_datetime())).insert()
        check(db.get_value(P,doc.name,"state")=="APPLIED","Etat inattendu")
    db.commit()
    for ref,*_ in plan: relevant[ref]["suite"]="Profil en attente créé"
    print("Profils créés en attente",len(plan),"| Habilitations accordées 0")

def group(rows):
    by={}
    for task,key,state,enabled,exists in rows:
        rec=by.setdefault(key,dict(status=state,exists=bool(exists),on=0,off=0,items=[]))
        rec["on" if enabled else "off"]+=1
        if not exists or state in ('Closed','Resolved') or not enabled:rec["items"].append(task)
    result=[]
    for key,r in by.items():
        if not r["items"]:continue
        reason=("Ticket introuvable" if not r["exists"] else
            "Clôture à contrôler" if r["status"]=="Closed" else
            "Vérifier la résolution" if r["status"]=="Resolved" else
            "Aucun compte actif affecté" if not r["on"] else "Vérifier les anciennes affectations")
        result.append(dict(ticket=key,action=reason,**r))
    return sorted(result,key=lambda r:(r["action"],str(r["ticket"])))
def tickets(f,folder,report):
    rows=f.db.sql("""SELECT t.name,t.reference_name,i.status,u.enabled,i.name
    FROM tabToDo t LEFT JOIN tabIssue i ON i.name=t.reference_name
    LEFT JOIN tabUser u ON u.name=t.allocated_to
    WHERE t.reference_type='Issue' AND t.status='Open' ORDER BY t.name""")
    g=group(rows)
    report["tickets"]=g
    print(len(rows),"affectations ouvertes |",sum(len(r['items']) for r in g),"à examiner sur",len(g),"tickets")
    for k,n in collections.Counter(r['action'] for r in g).items():print(k,n)
def bridge(f,folder,report):
    results={}
    report["tests"]=results
    port=report['port']
    for path in ['/api/method/ping','/portail-client','/ticket-libre','/ouvrir-ticket/new','/ss97-job-apply','/connexion-technicien','/espace-technicien','/ss97-auto35']:
        status,body,marker=probe_http(port,path)
        tag=str(status or 'inaccessible')
        if path=='/api/method/ping' and b'pong' in body:tag+=' pong'
        if path=='/ss97-auto35' and marker=='35':tag+=' démo'
        if path=='/portail-client' and b'/ss97-auto35.js' in body:tag+=' script auto inclus'
        results[path]=tag
    print("HTTP sans session",results)
    cfg=f.conf.get('ss97_ticket_bridge') or {}
    tech=f.conf.get('ss97_tech_os') or {}
    results["Distribution automatique configurée"]=isinstance(cfg,dict) and cfg.get('auto_dispatch_enabled') is True
    results["Tech OS configuré"]=isinstance(tech,dict) and tech.get("enabled") is True
    results["Tâche de distribution déclarée"]='dispatch_scheduler.run_pending' in str(f.get_hooks('scheduler_events'))
    results["Profils ACTIVE"]=f.db.count(P,{'state':'ACTIVE'})
    print("Bridge",results["Distribution automatique configurée"],"| Tech OS",results["Tech OS configuré"],"| Profils ACTIVE",results["Profils ACTIVE"])
    try:
        from rq import Worker
        from frappe.utils.background_jobs import get_redis_conn
        results["Workers visibles sur le Bench"]=len(Worker.all(connection=get_redis_conn()))
    except Exception:results["Workers visibles sur le Bench"]="Non vérifié"
    print("Workers visibles",results["Workers visibles sur le Bench"])
def render(report):
    def esc(x):return html.escape(str(x),quote=True)
    def table(labels,rows):
        return '<table><tr>'+''.join('<th>'+esc(x)+'</th>' for x in labels)+'</tr>'+''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</table>'
    out="""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SS97 · Revue privée</title>
<style>body{font:16px/1.5 system-ui;color:#162c45;background:#f2f6f7;max-width:1120px;margin:36px auto;padding:0 20px}table{width:100%;border-collapse:collapse;background:white;display:block;overflow:auto}td,th{padding:10px 18px;text-align:left;border-bottom:1px solid #dae5eb}th{background:#154c52;color:white}h2{margin-top:32px}small{color:#20585c}</style>
<small>SOFT SYSTEM 97 · SITE DE TEST · PRIVÉ</small><h1>Revue des dossiers</h1>"""
    out+=esc(report["date"])+table(["Traitement","Résultat"],report["étapes"].items())
    out+='<h2>Techniciens</h2>'+table(['Dossier','Contrat dans SS97','Filière','Suite'],[(k,v['contrat'],v['filière'],v['suite']) for k,v in report.get('candidatures',{}).items()])
    out+='<h2>Tickets à examiner</h2><p>Les compteurs portent sur les affectations. Un compte actif ne garantit pas une habilitation.</p>'+table(['Ticket','Statut','Comptes actifs','Indisponibles','Action'],[(r['ticket'],r['status'],r['on'],r['off'],r['action']) for r in report.get('tickets',[])])
    return out+'<h2>Accès sans session et configuration</h2><p>Une réponse HTTP ne valide pas la création ni la distribution du ticket.</p>'+table(['Vérification','Résultat'],report.get('tests',{}).items())+'</html>'
def main():
    os.umask(0o077)
    os.chdir(SITES)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        restrict(f)
        folder=Path(tempfile.mkdtemp(dir=SITES/SITE/'private',prefix='ss97-trio-'))
        report={"date":datetime.now().astimezone().isoformat(),"étapes":{},"port":pilot() or 8000}
        errors=0
        for label,func in [('1 Profils',run),('2 Affectations',tickets),('3 Parcours ticket',bridge)]:
            print('===',label,'===')
            try:
                func(f,folder,report)
                report["étapes"][label]="Traitement effectué"
            except Exception as exc:
                errors+=1
                report["étapes"][label]=type(exc).__name__
                print('Interruption',label,type(exc).__name__)
                (folder/(func.__name__+'.log')).write_text(traceback.format_exc())
            finally:f.db.rollback()
        (folder/'bilan.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
        htmlfile=folder/'bilan.html'
        htmlfile.write_text(render(report),encoding="utf-8")
        print('Rapport privé',htmlfile)
        print('FIN | sections interrompues',errors)
        return int(bool(errors))
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
