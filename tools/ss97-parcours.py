"""Contrôles fonctionnels en lecture seule du site SS97 de test."""
from pathlib import Path
import ast,os,sys
from datetime import datetime,timedelta
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
P='SS97 Technician Profile'
def check(ok):
    if not ok:raise ValueError('Résultat inattendu')
def flag(f,key):
    return 'oui' if (f.conf.get(key) or {}).get('enabled') is True else 'non'
def courses(f):
    from softsystem97.technician_os import api
    api._enabled()
    for track,label in [('L2','N2'),('BANK','N3'),('CYBER','N4')]:
        modules=api.course_for_track(track)
        print(label,len(modules),'modules')
        check(modules and all(m.get('title') and m.get('objective') for m in modules))
def examen(f):
    import softsystem97
    base=Path(softsystem97.__file__).resolve().parent
    found=set()
    for p in base.rglob('*.py'):
        if any(x in ('tests','node_modules','migrations') for x in p.parts) or p.name.startswith('test') or p.stat().st_size>1000000:continue
        try:tree=ast.parse(p.read_bytes())
        except (SyntaxError,ValueError):continue
        for n in tree.body:
            if isinstance(n,ast.FunctionDef) and any(k in (p.stem+' '+n.name).lower() for k in ('exam','quiz','qcm','assessment','test_technique')):
                if any('whitelist' in ast.unparse(d) for d in n.decorator_list):
                    found.add(str(p.relative_to(base))+':'+n.name)
    print('Fonctions examen repérées',len(found))
    for name in sorted(found)[:8]:print(name)
    print('Table tentatives',f.db.table_exists('SS97 Technician Exam Attempt'))
    if not found:print('Accès examen à localiser dans la version installée')
def workspace(f,num,kind):
    from softsystem97.technician_os import api
    u=f.db.get_value('SS97 Technician Application','SS97-TECH-'+num,'portal_user')
    check(u and u not in ('Administrator','Guest') and f.db.get_value('User',u,'enabled') and f.db.get_value('User',u,'user_type')=='Website User')
    p=f.db.get_value(P,{'candidate_user':u},['name','state','track','engagement'],as_dict=True)
    check(p and (p.state,p.track,p.engagement)==('IN_REVIEW','L2',kind))
    before=f.session.user
    try:
        f.set_user(u)
        data=api.get_my_workspace()
        view=data.get('profile') or {}
        check(view.get('profile_id')==p.name and view.get('state')=='IN_REVIEW' and data.get('training') and data.get('missions')==[])
        print(num,'espace candidat OK | formation N2 accessible | aucune mission')
        try:api._my_active_profile()
        except f.PermissionError:print(num,'accès technicien actif refusé comme prévu')
        else:raise ValueError('Accès prématuré')
    finally:f.set_user(before)
def tickets(f):
    print('Bridge actif',flag(f,'ss97_ticket_bridge'),'| distribution configurée',(f.conf.get('ss97_ticket_bridge') or {}).get('auto_dispatch_enabled') is True)
    print('Profils ACTIVE',f.db.count(P,{'state':'ACTIVE'}))
    q=f.db.sql("""SELECT COUNT(*),COUNT(DISTINCT t.reference_name) FROM tabToDo t INNER JOIN tabIssue i ON i.name=t.reference_name LEFT JOIN tabUser u ON u.name=t.allocated_to WHERE t.reference_type='Issue' AND t.status='Open' AND (i.status IN ('Closed','Resolved') OR COALESCE(u.enabled,0)=0)""")[0]
    print('Affectations à revoir',q[0],'sur',q[1],'tickets')
def consent(logic,out):
    pairs=[
        ('CREATED','CLIENT_READY',True),('CLIENT_READY','CLIENT_APPROVED',True),
        ('CLIENT_READY','DECLINED',True),('CLIENT_APPROVED','ENDED',True),
        ('CREATED','EXPIRED',True),('CLIENT_READY','EXPIRED',True),('CLIENT_APPROVED','EXPIRED',True),
        ('CREATED','CLIENT_APPROVED',False),('CLIENT_APPROVED','ACTIVE',False),
        ('DECLINED','ACTIVE',False),('DECLINED','CLIENT_READY',False),
        ('ENDED','CLIENT_APPROVED',False),('EXPIRED','CLIENT_READY',False)]
    failed=[a+' → '+b for a,b,want in pairs if bool(logic.can_transition(a,b))!=want]
    start=datetime(2026,1,1,12)
    if logic.assistance_window_end(start)!=start+timedelta(minutes=60):failed.append('Durée invitation')
    total=len(pairs)+1
    out['Règles locales validées']=f'{total-len(failed)}/{total}'
    if failed:
        out['Écarts par rapport à la version du dépôt']=', '.join(failed)
        raise ValueError('Écarts')
def remote(f):
    from softsystem97.remote import logic
    print('Assistance activée',flag(f,'ss97_remote_assist'),'| sessions enregistrées',f.db.count('SS97 Remote Session'))
    out={}
    try:consent(logic,out)
    finally:print('Consentement et expiration',out.get('Règles locales validées','incomplet'))
def run(f):
    errors=0
    for name,fn in [('Formations',courses),('Examen',examen),('00278',lambda f:workspace(f,'00278','FREELANCE')),('00279',lambda f:workspace(f,'00279','EMPLOYEE')),('Tickets',tickets),('Assistance',remote)]:
        try:fn(f)
        except Exception as e:
            errors+=1
            tb=e.__traceback__
            while tb.tb_next:tb=tb.tb_next
            print(name,'à vérifier',type(e).__name__,tb.tb_frame.f_code.co_name,tb.tb_lineno)
        finally:f.db.rollback()
    print('Contrôles en erreur',errors,'| aucune soumission, attribution ou connexion distante')
    return int(bool(errors))
if __name__=='__main__':
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        check(f.local.site==SITE and f.conf.get('db_host') in (None,'','localhost','127.0.0.1','::1') and f.db.sql('SELECT DATABASE()')[0][0]==f.conf.db_name and 'System Manager' in f.get_roles(f.session.user))
        sys.exit(run(f))
    finally:f.destroy()
