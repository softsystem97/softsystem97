"""Présélection SS97 sur le seul site de test, sans ouverture de navigateur."""
from pathlib import Path
import inspect,re,tempfile,os,sys,json,traceback
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
P='SS97 Technician Profile'
A='SS97 Technician Application'
N='SS97 Technician Notice'
E='SS97 Technician OS Event'
def require(ok,reason):
    if not ok:raise ValueError(reason)
def active(c):return isinstance(c,dict) and c.get('enabled') is True
def replace_file(path,old,new):
    require(not path.is_symlink() and path.read_bytes()==old,'Configuration modifiée')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        out.write(new);out.flush();os.fsync(out.fileno())
    try:
        require(path.read_bytes()==old,'Configuration modifiée')
        os.replace(out.name,path)
    finally:Path(out.name).unlink(missing_ok=True)
def config_change(raw,base):
    cfg=json.loads(raw)
    require(isinstance(base,dict),'Configuration Tech OS invalide')
    cfg['ss97_tech_os']=dict(base,enabled=True)
    return (json.dumps(cfg,ensure_ascii=False,indent=2)+'\n').encode()
def candidates(f):
    names=['SS97-TECH-00278','SS97-TECH-00279']
    rows=[]
    for name in names:
        a=f.db.get_value(A,name,['portal_user','technician_type','technician_active','recruitment_status'],as_dict=True)
        if not a or not a.portal_user:
            print(name,'référence absente ou sans compte');continue
        p=f.db.get_value(P,{'candidate_user':a.portal_user},['name','state','track','engagement','candidate_user'],as_dict=True)
        if not p:
            print(name,'aucun profil');continue
        print(name,p.track,p.engagement,p.state)
        if p.state!='APPLIED':continue
        expected={'standard':'L2','n2':'L2','l2':'L2','banque':'BANK','n3':'BANK','bank':'BANK','n4':'CYBER','cyber':'CYBER'}.get(str(a.technician_type).strip().lower())
        if not expected or p.track!=expected or a.recruitment_status!='Technicien actif' or not a.technician_active:continue
        account=f.db.get_value('User',p.candidate_user,['enabled','user_type'],as_dict=True)
        if not account or not account.enabled or account.user_type!='Website User' or p.candidate_user==f.session.user:continue
        roles=set(f.get_roles(p.candidate_user))
        if roles-{'All','Guest','Website User','Candidat SS97','SS97 Candidate'}:continue
        if not f.db.exists(E,{'entity_id':p.name,'entity_type':'PROFILE','action':'APPLIED'}):continue
        rows.append((name,p.name,p.candidate_user,p.track,p.engagement))
    require(len({x[1] for x in rows})==len(rows),'Doublon de profil')
    return rows
def run(f,folder,ask=input):
    from softsystem97.technician_os import api,notices
    require('System Manager' in f.get_roles(f.session.user),'Compte responsable requis')
    require(not notices._mail_enabled(),'Notifications actives, aucune modification')
    missing=[t for t in (P,E,N,'SS97 Technician Mission','SS97 Technician Document','SS97 Technician Settlement','SS97 Technician Exam Attempt') if not f.db.table_exists(t)]
    require(not missing,'Tables absentes : '+', '.join(missing))
    print('1. Profils sur le site test :',f.db.count(P))
    initial=candidates(f)
    f.db.rollback()
    if not initial:return print('Aucune candidature à passer en étude.')
    logs=list((ROOT/SITE/'private').glob('etude-*/incident.log'))
    require(logs,'Journal initial absent')
    last=max(logs,key=lambda x:x.stat().st_mtime_ns)
    require('Transition du dossier interdite' in last.read_text(errors='replace'),'Incident différent')
    selected=[tuple(x) for x in json.loads((last.parent/'dossiers-avant.json').read_bytes())]
    require(initial==selected and [(x[0],x[3],x[4]) for x in selected]==[('SS97-TECH-00278','L2','FREELANCE'),('SS97-TECH-00279','L2','EMPLOYEE')],'Sélection ou dossiers modifiés')
    params=list(inspect.signature(api.review_profile).parameters)
    print('Paramètres locaux',params)
    lines=inspect.getsource(api.review_profile).splitlines()
    for i,line in enumerate(lines):
        if 'Transition du dossier interdite' in line:
            print('Condition locale',' '.join(x.strip() for x in lines[max(0,i-2):i] if 'if ' in x or 'state' in x))
    from softsystem97.technician_os import rules
    allowed=getattr(rules,'PROFILE_TRANSITIONS',{}).get('APPLIED',())
    print('Depuis APPLIED',[x for x in allowed if isinstance(x,str) and re.fullmatch('[A-Z_]{1,40}',x)])
    check=getattr(api,'next_profile_state',None)
    if check:
        print('Règle locale',check('APPLIED','IN_REVIEW'))
        require(check('APPLIED','IN_REVIEW') is True,'Règle locale incompatible')
    key=next((x for x in ['state','new_state','target_state','next_state'] if x in params),None)
    require(key and 'profile_id' in params,'Signature locale différente')
    path=ROOT/SITE/'site_config.json'
    raw=path.read_bytes()
    base=f.conf.get('ss97_tech_os') or {}
    changed=None
    if not active(base):
        require(not f.db.count(P,{'state':'ACTIVE'}),'Autres profils actifs à contrôler')
        print('2. Tech OS ouvre les fonctions de candidature et formation du site test, pour tous les comptes admissibles.')
        require((last.parent/'config-avant.json').read_bytes()==raw,'Configuration différente de la précédente')
        changed=config_change(raw,base)
        (folder/'config-avant.json').write_bytes(raw)
    else: print('2. Tech OS déjà activé')
    (folder/'dossiers-avant.json').write_text(json.dumps(selected))
    f.db.rollback()
    committed=False
    installed=False
    try:
        if changed:
            replace_file(path,raw,changed)
            installed=True
            f.conf['ss97_tech_os']=dict(base,enabled=True)
        api._enabled()
        require(not notices._mail_enabled(),'Notifications actives')
        require(all(x in candidates_now for x in selected) if (candidates_now:=candidates(f)) else False,'Dossiers modifiés')
        f.flags.mute_emails=True
        for ref,pid,user,track,engagement in selected:
            locked=f.db.get_value(P,pid,['state','candidate_user','track','engagement'],as_dict=True,for_update=True)
            require(locked and (locked.state,locked.candidate_user,locked.track,locked.engagement)==('APPLIED',user,track,engagement),'Profil modifié')
            doc=f.get_doc(P,pid,for_update=True)
            require(doc.state=='APPLIED' and doc.candidate_user==user and doc.name==pid and doc.track==track and doc.engagement==engagement,'Document chargé différent')
            api.review_profile(**{'profile_id':pid,key:'IN_REVIEW'})
            require(f.db.exists(E,{'entity_id':pid,'entity_type':'PROFILE','action':'IN_REVIEW'}),'Événement absent')
            require(f.db.get_value(P,pid,'state')=='IN_REVIEW','Transition refusée')
            require(f.db.exists(N,{'profile':pid,'kind':'IN_REVIEW','state':'HELD'}),'Notification non retenue')
        f.db.commit()
        committed=True
    except BaseException:
        f.db.rollback()
        if installed and not committed:
            replace_file(path,changed,raw)
            f.conf['ss97_tech_os']=base
        raise
    print('3. EN ÉTUDE :',len(selected),'| aucun examen validé | aucune habilitation accordée | notifications retenues')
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
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix='reprise-etude-'))
        print('Sauvegarde privée',folder)
        try:run(f,folder)
        except Exception as e:
            (folder/'incident.log').write_text(traceback.format_exc())
            print('Arrêt',type(e).__name__,str(e)[:110] if type(e)==ValueError and e.__traceback__ and traceback.extract_tb(e.__traceback__)[-1].name=='require' else 'Voir incident.log')
            print('Origine',[(Path(x.filename).name,x.name,x.lineno) for x in traceback.extract_tb(e.__traceback__)[-8:]])
            return 1
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
