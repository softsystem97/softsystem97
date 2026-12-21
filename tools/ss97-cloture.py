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
def backup():
    folder=Path(tempfile.mkdtemp(prefix='avant-cloture-',dir=PRIVATE))
    cli=[shutil.which('bench')] if shutil.which('bench') else [sys.executable,'-m','frappe.utils.bench_helper','frappe']
    cmd=cli+['--site',SITE,'backup','--backup-path',str(folder)]
    with (folder/'backup.log').open('wb') as log:
        proc=subprocess.run(cmd,cwd=BENCH if len(cli)==1 else SITES,stdout=log,stderr=subprocess.STDOUT,timeout=420)
    if proc.returncode or not any(p.is_file() and p.stat().st_size>0 and ('.sql' in p.name or 'database' in p.name) for p in folder.rglob('*')):
        sys.exit('Sauvegarde non confirmée. Aucune clôture. Journal privé : '+str(folder/'backup.log'))
    print('Sauvegarde effectuée',folder,flush=True)
    return folder
def list_rows(f,lock=False):
    return f.db.sql("""SELECT t.name,t.reference_name,t.allocated_to,t.modified
        FROM tabToDo t INNER JOIN tabIssue i ON i.name=t.reference_name
        WHERE t.reference_type='Issue' AND t.status='Open' AND i.status='Closed'
        ORDER BY t.name"""+(' FOR UPDATE' if lock else ''))
def close(f,rows):
    for name,issue,user,modified in rows:
        t=f.get_doc('ToDo',name)
        if (t.status,t.reference_type,t.reference_name,t.allocated_to,str(t.modified))!=('Open','Issue',issue,user,str(modified)) or f.db.get_value('Issue',issue,'status')!='Closed':
            raise RuntimeError('Dossier modifié pendant le contrôle')
        t.status='Closed'
        t.save()
        if f.db.get_value('ToDo',name,'status')!='Closed' or f.db.get_value('Issue',issue,'status')!='Closed':
            raise RuntimeError('Contrôle après enregistrement échoué')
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
        before=list_rows(f)
        print('Affectations ouvertes sur tickets Closed :',len(before),flush=True)
        if not before:return
        f.db.rollback()
        folder=backup()
        try:
            rows=list_rows(f,True)
            if rows!=before:raise RuntimeError('Liste modifiée pendant la sauvegarde')
            (folder/'avant.json').write_text(json.dumps(rows,default=str))
            close(f,rows)
            if list_rows(f,True):raise RuntimeError('Affectations restantes, annulation')
            f.db.commit()
        except BaseException as e:
            f.db.rollback()
            print('Transaction interrompue',type(e).__name__,'Vérifier le compteur avant de relancer.')
            raise
        print('Clôtures validées :',len(rows),'| encore ouvertes sur Closed :',len(list_rows(f)))
    finally:f.destroy()
if __name__=='__main__':
    main()
    audit=Path.home()/'ss97-auto35.py'
    if audit.is_file() and hashlib.sha256(audit.read_bytes()).hexdigest()=='3a011b670441638d6f02680d339698eb45e3c1fde0b5d089f3f394290c4fff19':
        sys.exit(subprocess.run([sys.executable,str(audit),'audit']).returncode)
