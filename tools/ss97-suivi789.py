"""SS97 7-9: local review, isolated RQ receipt and previews. No outgoing messages."""
from pathlib import Path
from urllib.parse import quote,urlsplit,urljoin
from html import escape
from datetime import datetime
import os,json,tempfile,sys,uuid,subprocess,shutil,http.client,traceback,collections
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
def esc(value):return escape(str(value or '—'))
def select_tickets(rows):
    groups={}
    for task,key,state,enabled,exists in rows:
        rec=groups.setdefault(key,dict(status=state,exists=bool(exists),on=0,off=0,items=[]))
        rec["on" if enabled else "off"]+=1
        if not exists or state in ('Closed','Resolved') or not enabled:rec["items"].append(task)
    result=[]
    for key,r in groups.items():
        if not r["items"]:continue
        reason=3 if not r['exists'] or r['status']=='Closed' else 2 if r['status']=='Resolved' else 0 if not r['on'] else 1
        result.append(dict(ticket=key,priority=reason,**r))
    return sorted(result,key=lambda r:(r["priority"],str(r["ticket"])))
def route(port,path):
    visited=set()
    for _ in range(5):
        if path in visited:return 'Boucle de redirection'
        visited.add(path)
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=4)
        try:
            conn.request('GET',path,headers={'Host':f'{SITE}:{port}'})
            resp=conn.getresponse()
            dest=resp.getheader('Location')
            if resp.status not in (301,302,303,307,308) or not dest:
                return f'HTTP {resp.status} · '+path.split('?')[0]
            target=urlsplit(urljoin(f'http://{SITE}:{port}'+path,dest))
            if target.scheme!='http' or target.netloc!=f'{SITE}:{port}':return 'Renvoi hors du site, non suivi'
            path=target.path+('?' + target.query if target.query else '')
        except (OSError,http.client.HTTPException,ValueError):return 'Indisponible'
        finally:conn.close()
    return 'Trop de redirections'
def planning(f,r):
    rows=f.db.sql("""SELECT t.name,t.reference_name,i.status,u.enabled,i.name
    FROM tabToDo t LEFT JOIN tabIssue i ON i.name=t.reference_name
    LEFT JOIN tabUser u ON u.name=t.allocated_to
    WHERE t.reference_type='Issue' AND t.status='Open' ORDER BY t.name""")
    r['tickets']=select_tickets(rows)
    print('Tickets par priorité',dict(collections.Counter(x['priority'] for x in r['tickets'])))
    r['profiles']=f.db.count('SS97 Technician Profile',{'state':'ACTIVE'})
    r['contracts']=f.db.sql("""SELECT name,technician_type,contract_type,recruitment_status,technician_active
    FROM `tabSS97 Technician Application` WHERE technician_active=1 OR recruitment_status='Technicien actif' ORDER BY name""")
    print('Profils ACTIVE',r['profiles'],'| contrats et statuts à vérifier',len(r['contracts']))
    print('Attribution automatique inchangée')
def receipt(f,r):
    from rq import Worker,SimpleWorker,Queue
    from frappe.utils.background_jobs import get_redis_conn
    from rq.serializers import JSONSerializer
    import operator
    if urlsplit(f.conf.get('redis_queue') or '').hostname not in ('localhost','127.0.0.1','::1'):
        raise RuntimeError('File non locale')
    redis=get_redis_conn()
    r['workers']=len(Worker.all(connection=redis))
    print('Workers visibles avant essai',r['workers'])
    token=uuid.uuid4().hex
    q=Queue('ss97pilot'+token,connection=redis,serializer=JSONSerializer)
    ref='TEST-'+token[:10]
    job=q.enqueue(operator.add,'Reçu ',ref,result_ttl=90,ttl=90,failure_ttl=120)
    w=SimpleWorker([q],connection=redis,serializer=JSONSerializer)
    w.work(burst=True,max_jobs=1,logging_level='ERROR')
    job.refresh()
    if not job.is_finished or job.return_value()!='Reçu '+ref:raise RuntimeError('Réception non confirmée')
    r['receipt']='Reçu '+ref
    print('Essai RQ isolé validé',ref,'| worker de test terminé')
def notices(f,r):
    r['pages']={path:route(r['port'],path) for path in ['/ticket-libre','/ouvrir-ticket/new','/ss97-job-apply','/connexion-technicien','/espace-technicien','/portail-client']}
    print('Pages sans connexion',r['pages'])
    r['mail']={key:f.db.count('Email Queue',{'status':key}) for key in ('Not Sent','Error','Sending')} if f.db.table_exists('Email Queue') else {}
    print('File e-mail du site',r['mail'],'| aucun envoi')
def render(r):
    base='http://'+SITE+':'+str(r['port'])
    def link(kind,k):
        return '<a rel="noreferrer" target="_blank" href="'+base+'/app/'+kind+'/'+quote(str(k),safe='')+'">'+esc(k)+'</a>'
    page="""<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SS97 | Suivi privé</title>
<style>body{background:#f2f6fa;color:#142d46;font:16px/1.5 system-ui;max-width:1020px;padding:24px;margin:auto}article,details{padding:16px;margin:9px 0;background:white;border-radius:12px}a{color:#006b64;font-weight:bold}summary{cursor:pointer}h2{font-size:21px;margin:28px 0 8px}small{color:#506078}h1{margin:6px 0}article{overflow-wrap:anywhere}button{padding:10px 18px;font:inherit;background:#114a51;color:white;border:0;border-radius:8px;cursor:pointer}p{margin:8px 0}</style>
<small>SOFT SYSTEM 97 · SITE DE TEST · DOCUMENT PRIVÉ</small><h1>Suivi des interventions</h1>"""
    page+=esc(r['time'])+'<p>Les liens ouvrent les fiches locales avec les droits de la session Frappe. Aucune attribution ou notification automatique.</p>'
    for err in r['errors']:page+='<article>'+esc(err)+'</article>'
    for i,title in enumerate(['Sans compte actif affecté','Anciennes affectations à vérifier','Résolution à confirmer','Autres écarts']):
        rows=[x for x in r['tickets'] if x['priority']==i]
        page+=f'<h2>{title} ({len(rows)})</h2>'
        for x in rows:
            page+='<details'+(' open' if i==0 else '')+'><summary>'+esc(x['ticket'])+' · '+esc(x['status'])+f" · {len(x['items'])} affectation(s) à revoir</summary><p>"
            if x['exists']:page+=link('issue',x['ticket'])
            page+='</p><p>'+', '.join(link('todo',a) for a in x['items'])+'</p>'
            if i==0:page+='<b>Brouillon interne · non envoyé</b><p>Le ticket '+esc(x['ticket'])+' n’a plus de compte actif affecté. Merci de vérifier la spécialité requise et de désigner un technicien habilité.</p>'
            page+='</details>'
    page+='<h2>Contrats et candidatures</h2><p>Vérifier le contrat signé avant de renseigner la fiche. Une case cochée seule ne valide pas un accès.</p>'
    for name,track,mode,status,flag in r['contracts']:
        page+='<article>'+link('ss97-technician-application',name)+' · '+esc(track)+' · '+esc(mode or 'Contrat manquant')+' · '+esc(status)+' · case '+('cochée' if flag else 'non cochée')+'</article>'
    page+='<h2>Réception et notifications</h2><article>Test de file isolée · '+esc(r.get('receipt','Non confirmé'))+'<br>Workers avant essai · '+escape(str(r.get('workers','inconnu')))+'<br>File e-mail · '+escape(str(r.get('mail',{})))+'</article>'
    for path,result in r.get('pages',{}).items():page+='<p><a href="'+base+path+'">'+path+'</a> · '+esc(result)+'</p>'
    return page+'</html>'
def main():
    os.umask(0o077)
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        if f.local.site!=SITE or f.conf.get('db_host') not in (None,'','localhost','127.0.0.1','::1') or f.db.sql('SELECT DATABASE()')[0][0]!=f.conf.db_name:sys.exit('Site local à vérifier')
        folder=Path(tempfile.mkdtemp(prefix='suivi789-',dir=ROOT/SITE/'private'))
        r=dict(time=datetime.now().isoformat(timespec='minutes'),tickets=[],contracts=[],errors=[],port=8000)
        if route(8000,'/ss97-auto35')=='Indisponible':r['port']=8035
        for n,fun in enumerate([planning,receipt,notices],7):
            print('=== BLOC',n,'===')
            try:fun(f,r)
            except Exception as exc:
                msg=f'Bloc {n} incomplet : {type(exc).__name__}'
                print(msg);r['errors'].append(msg)
                (folder/f'bloc{n}.log').write_text(traceback.format_exc())
            finally:f.db.rollback()
        path=folder/'suivi.html'
        path.write_text(render(r),encoding='utf-8')
        print('Rapport privé',path)
        explorer=shutil.which('explorer.exe') or '/mnt/c/Windows/explorer.exe'
        if shutil.which('wslpath') and Path(explorer).exists():
            try:
                win=subprocess.check_output(['wslpath','-w',str(path)],text=True).strip()
                subprocess.Popen([explorer,win],cwd='/mnt/c',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except (OSError,subprocess.SubprocessError):print('Ouverture manuelle nécessaire')
        print('FIN | blocs incomplets',len(r['errors']))
        return int(bool(r['errors']))
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
