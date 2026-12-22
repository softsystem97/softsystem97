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
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix="roles97-"))
        print('Dossier privé',folder)
        try:run(f,folder)
        except Exception as e:
            f.db.rollback()
            (folder/'incident.log').write_text(traceback.format_exc())
            print('Arrêt',type(e).__name__,str(e)[:110] if type(e)==ValueError and e.__traceback__ and traceback.extract_tb(e.__traceback__)[-1].name=='require' else 'Voir incident.log')
            print('Origine',[(Path(x.filename).name,x.name,x.lineno) for x in traceback.extract_tb(e.__traceback__)[-8:]])
            return 1
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
