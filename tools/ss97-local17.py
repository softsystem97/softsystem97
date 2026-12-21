"""Close stale open ToDos on Closed Issues in the SS97 local test site only."""
import os,sys,subprocess,shutil,tempfile,json,hashlib
from pathlib import Path
SITE='ss97-test.localhost'
BENCH=Path.home()/'frappe-bench'
SITES=BENCH/'sites'
PRIVATE=SITES/SITE/'private'
def guard(cfg,others):
    db=cfg.get('db_name')
    if not db or cfg.get('db_host') not in (None,'','localhost','127.0.0.1','::1'):
        sys.exit('Base non locale ou inconnue, arrêt.')
    if any(x.get('db_name')==db for x in others):
        sys.exit('Base utilisée par plusieurs sites, arrêt.')
def config():
    common=SITES/'common_site_config.json'
    cfg=json.loads(common.read_text()) if common.exists() else {}
    cfg.update(json.loads((SITES/SITE/'site_config.json').read_text()))
    guard(cfg,[json.loads(p.read_text()) for p in SITES.glob('*/site_config.json') if p.parent.name!=SITE])
    return cfg
from datetime import datetime
import collections,base64,gzip,traceback
def encode(value):
    if isinstance(value,(bytes,bytearray,memoryview)):
        return {'base64':base64.b64encode(value).decode()}
    return str(value)
def snapshot(f,rows,folder):
    todos={r[0] for r in rows}
    issues={r[1] for r in rows}
    if not todos or len(rows)!=len(todos) or len(rows)>291:
        raise ValueError('Volume inattendu')
    data={'site':SITE}
    for table,names,status in [('Issue',issues,'Closed'),('ToDo',todos,'Open')]:
        args=tuple(sorted(names))
        select='SELECT * FROM `tab'+table+'` WHERE name IN ('+','.join(['%s']*len(names))+') ORDER BY name FOR UPDATE'
        records=f.db.sql(select,args,as_dict=True)
        if {d['name'] for d in records}!=names or any(d['status']!=status for d in records):
            raise ValueError('Copie incomplète')
        data[table]=records
    if {(d['name'],d['reference_name']) for d in data['ToDo']}!={(r[0],r[1]) for r in rows}:
        raise ValueError('Références divergentes')
    for table in ('SS97 Ticket Bridge Event','SS97 Remote Session','SS97 Remote Event'):
        if f.db.table_exists(table):
            if f.db.sql('SELECT name FROM `tab'+table+'` LIMIT 1 FOR UPDATE'):
                raise ValueError('Événements ou sessions présents, revue nécessaire')
    payload=json.dumps(data,ensure_ascii=False,default=encode).encode()
    file=folder/'avant.json.gz'
    with file.open('xb') as out:
        out.write(gzip.compress(payload))
        out.flush()
        os.fsync(out.fileno())
    reread=gzip.decompress(file.read_bytes())
    if reread!=payload or len(json.loads(reread)['ToDo'])!=len(rows):
        raise ValueError('Erreur de relecture')
    (folder/'avant.sha256').write_text(hashlib.sha256(payload).hexdigest())
    print('Copie ciblée vérifiée :',len(rows),'affectations et',len(issues),'tickets',flush=True)
def apply(f,folder):
    step='sélection'
    try:
        rows=list_rows(f,True)
        print('À clôturer :',len(rows),flush=True)
        if not rows:
            f.db.rollback()
            return
        step='sauvegarde'
        snapshot(f,rows,folder)
        step='correction locale'
        f.flags.mute_emails=True
        close(f,rows,folder)
        step='contrôle final'
        if list_rows(f,True):raise RuntimeError('Affectations restantes')
        step='validation'
        f.db.commit()
    except Exception as e:
        f.db.rollback()
        (folder/'erreur.log').write_text(traceback.format_exc())
        print('Interruption :',step,type(e).__name__,'| encore ouvertes sur Closed :',len(list_rows(f)),flush=True)
        if type(e) is ValueError:print(str(e))
        return 1
    try:
        for name,issue,_,_ in rows:f.clear_document_cache('ToDo',name)
        for issue in {r[1] for r in rows}:f.clear_document_cache('Issue',issue)
    except Exception:print('Cache applicatif à rafraîchir')
    print('Clôtures validées :',len(rows),'| encore ouvertes sur Closed :',len(list_rows(f)),flush=True)
    return 0
def list_rows(f,lock=False):
    return f.db.sql("""SELECT t.name,t.reference_name,t.allocated_to,t.modified
        FROM tabToDo t INNER JOIN tabIssue i ON i.name=t.reference_name
        WHERE t.reference_type='Issue' AND t.status='Open' AND i.status='Closed'
        ORDER BY t.name"""+(' FOR UPDATE' if lock else ''))
def close(f,rows,folder):
    # One-off local repair only. No global setting changes, no arbitrary server scripts.
    old=sorted(PRIVATE.glob('ss97-reprise-*/avant.json.gz'),key=lambda p:p.stat().st_mtime,reverse=True)
    prior=next((x for x in old if (x.parent/'erreur.log').exists() and 'ServerScriptNotEnabled' in (x.parent/'erreur.log').read_text(errors='replace')),None)
    if not prior:raise ValueError('Copie de l’échec précédent introuvable')
    raw=gzip.decompress(prior.read_bytes())
    if hashlib.sha256(raw).hexdigest()!=(prior.parent/'avant.sha256').read_text().strip():raise ValueError('Copie précédente altérée')
    previous=json.loads(raw)
    ids={a[0] for a in rows}
    issues={a[1] for a in rows}
    if previous['site']!=SITE or len(ids)!=291 or len(issues)!=17 or {t['name'] for t in previous['Issue']}!=issues:
        raise ValueError('Périmètre différent des 291 affectations et 17 tickets')
    if {(t['name'],t['reference_name'],t['allocated_to'],str(t['modified'])) for t in previous['ToDo']}!={(n,i,u,str(m)) for n,i,u,m in rows}:
        raise ValueError('Affectations modifiées depuis la copie')
    for name,issue,user,modified in rows:
        f.db.set_value('ToDo',name,'status','Closed')
    for issue in sorted(issues):
        if f.db.sql("SELECT name FROM tabToDo WHERE reference_type='Issue' AND reference_name=%s AND status='Open' FOR UPDATE",(issue,)):
            raise ValueError('Affectation ouverte restante')
        if f.db.get_value('Issue',issue,'status')!='Closed':
            raise ValueError('Ticket rouvert')
        if f.db.get_value('Issue',issue,'_assign') not in (None,'','[]'):
            f.db.set_value('Issue',issue,'_assign','[]',update_modified=False)
        if f.db.get_value('Issue',issue,'_assign') not in (None,'','[]'):
            raise ValueError('Index du ticket incohérent')
    found=f.db.sql("SELECT name,reference_name,allocated_to,status FROM tabToDo WHERE name IN ("+','.join(['%s']*len(ids))+") FOR UPDATE",tuple(sorted(ids)))
    if set(found)!={(n,i,u,'Closed') for n,i,u,m in rows}:raise ValueError('Écart après écriture')
    (folder/'controle.json').write_text(json.dumps({'site':SITE,'statut_attendu':'Closed','affectations':sorted(ids),'tickets':sorted(issues)}))
def candidates(f):
    r=f.db.sql("""SELECT recruitment_status,technician_active,count(*) FROM `tabSS97 Technician Application`
        GROUP BY recruitment_status,technician_active""")
    both=sum(n for s,a,n in r if s=='Technicien actif' and a==1)
    label=sum(n for s,a,n in r if s=='Technicien actif' and a!=1)
    flag=sum(n for s,a,n in r if s!='Technicien actif' and a==1)
    print('Techniciens : deux indicateurs actifs',both,'| libellé seul',label,'| case seule',flag)
    print('Profils',f.db.count('SS97 Technician Profile'),'| Job Applicant présent',bool(f.db.exists('DocType','Job Applicant')))
def main():
    os.umask(0o077)
    os.chdir(SITES)
    cfg=config()
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        if f.local.site!=SITE or f.db.sql('SELECT DATABASE()')[0][0]!=cfg['db_name']:
            sys.exit('Mauvais site ou base, arrêt.')

        folder=Path(tempfile.mkdtemp(prefix='ss97-reprise-',dir=PRIVATE))
        print('Dossier privé',folder,flush=True)
        f.db.rollback()
        rc=apply(f,folder)
        for func in (assignments,candidates):
            try:func(f)
            except Exception as e:print('Relevé partiel',func.__name__,type(e).__name__)
        return rc
    finally:f.destroy()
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

if __name__=='__main__':sys.exit(main())
