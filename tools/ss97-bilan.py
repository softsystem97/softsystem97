"""Contrôles locaux SS97, sans changement des dossiers métier."""
import collections, hashlib, http.client, json, os, socket, subprocess, sys, tempfile
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'
SITES=ROOT/'sites'
PILOT=Path.home()/'ss97-pilot35.py'
def http(port,path):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
    try:
        c.request('GET',path,headers={'Host':f'{SITE}:{port}'})
        r=c.getresponse()
        return r.status,r.read(3000000),r.getheader('X-SS97-Pilot')
    except (OSError,http.client.HTTPException):return 0,b'',None
    finally:c.close()
def pilot():
    for port in (8000,8035):
        if http(port,'/ss97-auto35')[2]=='35':return port
def tri(rows):
    groups=collections.Counter()
    items=[]
    for ref,issue,status,enabled,exists in rows:
        kind=('ticket absent' if not exists else
              'clos ou résolu + compte indisponible' if status in ('Closed','Resolved') and not enabled else
              'clos ou résolu + compte actif' if status in ('Closed','Resolved') else
              'autre statut + compte indisponible' if not enabled else None)
        if kind:
            groups[kind]+=1
            items.append(dict(affectation=ref,ticket=issue,statut=status,motif=kind))
    return dict(groups),items
def routes(port):
    for path in ['/api/method/ping','/portail-client','/ss97-auto35','/ss97-auto35.js','/ticket-libre','/ouvrir-ticket/new','/ss97-job-apply','/connexion-technicien','/espace-technicien']:
        code,data,marker=http(port,path)
        hint=''
        if path=='/portail-client':hint='lien JS inclus' if b'/ss97-auto35.js' in data else 'inclusion à vérifier'
        if path=='/ss97-auto35':hint='démo' if marker=='35' and b'Mes 35' in data else 'à vérifier'
        if path=='/api/method/ping':hint='pong' if b'pong' in data else 'à vérifier'
        print(path,code or 'indisponible',hint)
def technicians(f):
    for name in ['SS97 Technician Application','Job Applicant','SS97 Technician Profile']:
        if not f.db.exists('DocType',name):print(name,'absent');continue
        meta=f.get_meta(name)
        fields=[x.fieldname for x in meta.fields if x.fieldtype in ('Select','Check') and any(w in x.fieldname for w in ('track','state','status','level','niveau','active','exam','approved','validated','specialty'))]
        print(name,f.db.count(name),'champs',','.join(fields) or 'sans état structuré identifié')
        for field in fields[:6]:
            opts=set((meta.get_field(field).options or '').splitlines())|{'0','1','N2','N3','N4','L2','BANK','CYBER'}
            counts=collections.Counter()
            for row in f.get_all(name,fields=[field],limit_page_length=0):
                v=str(row.get(field) if row.get(field)!=None else '')
                counts[v if v and v in opts else ('autre' if v else 'vide')]+=1
            print(field,dict(counts))
def services(f):
    import redis
    for key in ('redis_cache','redis_queue','redis_socketio'):
        url=f.conf.get(key) or ''
        if urlparse(url).hostname not in ('127.0.0.1','localhost'):print(key,'non local ou non défini');continue
        try:
            r=redis.Redis.from_url(url,socket_connect_timeout=2,socket_timeout=2)
            print(key,'PONG' if r.ping() else 'à vérifier')
            if key=='redis_queue':
                from rq import Worker
                print('Workers RQ visibles sur le bench',len(Worker.all(connection=r)))
        except Exception as e: print(key,type(e).__name__)
    br=f.conf.get('ss97_ticket_bridge') or {}
    print('Bridge auto_dispatch_enabled',isinstance(br,dict) and br.get('auto_dispatch_enabled') is True)
    print('Scheduler en pause (configuration)',bool(f.conf.get('pause_scheduler')))
    print('Hook de distribution présent','dispatch_scheduler.run_pending' in str(f.get_hooks('scheduler_events')))
    for dt in ['SS97 Remote Session','SS97 Remote Event','SS97 Ticket Bridge Event','Payment Request','Payment Entry','Sales Invoice']:
        if f.db.exists('DocType',dt):print(dt,f.db.count(dt))
def assignments(f):
    rows=f.db.sql("""SELECT t.name,t.reference_name,i.status,u.enabled,i.name
    FROM tabToDo t LEFT JOIN tabIssue i ON i.name=t.reference_name
    LEFT JOIN tabUser u ON u.name=t.allocated_to
    WHERE t.reference_type='Issue' AND t.status='Open' ORDER BY t.name""")
    groups,items=tri(rows)
    print('Tickets',f.db.count('Issue'),'affectations ouvertes',len(rows),'à examiner',len(items))
    for k,v in groups.items():print(k,v)
    print('Tickets distincts concernés',len(set(i['ticket'] for i in items if i['ticket'])))
    with tempfile.NamedTemporaryFile(mode='w',dir=SITES/SITE/'private',prefix='ss97-revue-',suffix='.json',delete=False,encoding='utf-8') as out:
        json.dump({'date':datetime.now().astimezone().isoformat(),'groupes':groups,'revue':items},out,ensure_ascii=False,indent=2)
        print('Revue privée',out.name)
def main():
    os.chdir(SITES)
    if not (SITES/SITE/'site_config.json').is_file():sys.exit('Site de test introuvable')
    port=pilot()
    if not port and '--restart' in sys.argv and PILOT.exists() and hashlib.sha256(PILOT.read_bytes()).hexdigest()=='53a0e6f7329b15641afb44a977e3c92da8ab69406c423d6703363b7250b0a981':
        subprocess.run([sys.executable,str(PILOT)],timeout=90)
        port=pilot()
    print('=== Contrôles HTTP sans session ===',port or 'pilote absent')
    errors=[]
    if port:routes(port)
    else:errors.append('pilote')
    import frappe
    try:
        frappe.init(site=SITE)
        frappe.connect()
        for func in [services,technicians,assignments]:
            try:func(frappe)
            except Exception as e:
                errors.append(func.__name__)
                print(func.__name__,type(e).__name__)
                frappe.db.rollback()
        frappe.db.rollback()
    finally:frappe.destroy()
    print('=== Fin du relevé. Sections incomplètes :',','.join(errors) or 'aucune','===')
    return int(bool(errors))
if __name__=='__main__':sys.exit(main())
