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
import gzip,re
def reason(log):
    if not log.is_file():return 'journal absent'
    with log.open('rb') as h:
        h.seek(max(0,log.stat().st_size-32768))
        data=h.read().lower()
    for pat,label in [(b'no such option','option Bench inconnue'),(b'no such command','commande Bench inconnue'),(b'access denied','accès SQL refusé'),(b'no space left','espace disque insuffisant'),(b'permission denied','droits fichiers insuffisants'),(b'not found','outil ou chemin introuvable'),(b'no such file','fichier introuvable'),(b'connection refused','connexion refusée'),(b'modulenotfounderror','module absent')]:
        if pat in data:return label
    return 'cause non identifiée'
def valid(path):
    if not path.is_file() or path.is_symlink():return False
    try:
        with path.open('rb') as h:compressed=h.read(2)==b'\x1f\x8b'
        required={b'INSERT INTO `tabToDo`',b'INSERT INTO `tabIssue`',b'CREATE TABLE `tabIssue`',b'CREATE TABLE `tabToDo`'}
        last=b''
        with (gzip.open if compressed else open)(path,'rb') as h:
            while block:=h.read(1024*1024):
                block=last+block
                required={s for s in required if s not in block}
                last=block[-100:]
        return not required
    except (OSError,EOFError,gzip.zlib.error):return False
def native(folder,cfg):
    binary=shutil.which('mariadb-dump') or shutil.which('mysqldump')
    if not binary:return False
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_-]*',cfg['db_name']):return False
    out=folder/'local.sql'
    values={'user':cfg.get('db_user') or cfg['db_name'],'password':cfg.get('db_password') or '', 'host':cfg.get('db_host') or 'localhost','port':int(cfg.get('db_port') or 3306)}
    if cfg.get('db_socket'):values['socket']=cfg['db_socket']
    def quote(v):return json.dumps(str(v),ensure_ascii=False)
    settings='[client]\n'+''.join(k+'='+quote(v)+'\n' for k,v in values.items())
    with os.fdopen(os.memfd_create('ss97-client'),'wb') as opt, out.open('xb') as data,(folder/'sql.log').open('wb') as err:
        opt.write(settings.encode());opt.flush();opt.seek(0)
        cmd=[binary,'--defaults-file=/proc/self/fd/'+str(opt.fileno()),'--single-transaction','--quick','--skip-lock-tables','--no-tablespaces','--hex-blob',cfg['db_name']]
        r=subprocess.run(cmd,stdout=data,stderr=err,pass_fds=(opt.fileno(),),timeout=600)
        data.flush();os.fsync(data.fileno())
    return r.returncode==0 and valid(out)
def backup(cfg):
    prev=max(PRIVATE.glob('avant-cloture-*/backup.log'),key=lambda p:p.stat().st_mtime,default=None)
    if prev:print('Journal précédent :',reason(prev),flush=True)
    folder=Path(tempfile.mkdtemp(prefix='cloture-v2-',dir=PRIVATE))
    print('Dossier privé :',folder,flush=True)
    exe=shutil.which('bench')
    if exe:
        log=folder/'bench.log'
        with log.open('wb') as h:
            r=subprocess.run([exe,'--site',SITE,'backup','--backup-path-db',str(folder/'database.sql.gz')],cwd=BENCH,stdout=h,stderr=subprocess.STDOUT,timeout=600)
        if r.returncode==0 and any(valid(p) for p in folder.glob('database*')):return folder
        print('Bench :',reason(log),flush=True)
    print('Tentative de sauvegarde SQL directe',flush=True)
    if native(folder,cfg):return folder
    sys.exit('Aucune clôture. Export SQL non confirmé : '+reason(folder/'sql.log'))
def list_rows(f,lock=False):
    return f.db.sql("""SELECT t.name,t.reference_name,t.allocated_to,t.modified
        FROM tabToDo t INNER JOIN tabIssue i ON i.name=t.reference_name
        WHERE t.reference_type='Issue' AND t.status='Open' AND i.status='Closed'
        ORDER BY t.name"""+(' FOR UPDATE' if lock else ''))
def close(f,rows):
    for n,(name,issue,user,modified) in enumerate(rows,1):
        t=f.get_doc('ToDo',name)
        if (t.status,t.reference_type,t.reference_name,t.allocated_to,str(t.modified))!=('Open','Issue',issue,user,str(modified)) or f.db.get_value('Issue',issue,'status')!='Closed':
            raise RuntimeError('Dossier modifié pendant le contrôle')
        t.status='Closed'
        t.save()
        if n%50==0:print(n,'sur',len(rows),'en cours',flush=True)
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
        if len(before)>291:sys.exit('Plus de 291 lignes, arrêt avant modification.')
        folder=backup(cfg)
        print('Export SQL vérifié, traitement en cours',flush=True)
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
