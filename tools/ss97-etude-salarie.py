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

def run(f,folder):
    from softsystem97.technician_os import api,notices
    api._enabled()
    reviewer=api._manager()
    require(reviewer==f.session.user and 'System Manager' in f.get_roles(reviewer),'Responsable requis')
    require(not notices._mail_enabled(),'Notifications actives')
    f.flags.mute_emails=True
    logs=list((ROOT/SITE/'private').glob('etude-*/incident.log'))
    require(logs,'Sélection initiale absente')
    prev=max(logs,key=lambda x:x.stat().st_mtime_ns).parent
    records=json.loads((prev/'dossiers-avant.json').read_bytes())
    require(len(records)==2 and len({r[1] for r in records})==2 and len({r[2] for r in records})==2,'Sélection ambiguë')
    first,row=records
    ref,pid,user,track,kind=row
    require(first[0]=='SS97-TECH-00278' and ref=='SS97-TECH-00279' and track=='L2' and kind=='EMPLOYEE','Sélection différente')
    def check_first():
        other=f.db.get_value(P,first[1],['candidate_user','state','engagement','track'])
        require(other and tuple(other)==(first[2],'IN_REVIEW','FREELANCE','L2'),'Vérifier le profil indépendant')
    check_first()
    app=f.db.get_value(A,ref,'portal_user',for_update=True)
    require(app==user and user!=reviewer,'Lien candidat incorrect')
    doc=api._profile_by_id(pid,lock=True)
    require((doc.name,doc.candidate_user,doc.engagement,doc.track)==(pid,user,kind,track),'Profil différent')
    event={'entity_type':'PROFILE','entity_id':pid,'action':'IN_REVIEW'}
    notice={'profile':pid,'kind':'IN_REVIEW','state':'HELD'}
    if doc.state=='IN_REVIEW':
        require(f.db.exists(E,event) and f.db.exists(N,notice),'Historique à examiner')
        print(ref,'déjà en étude, aucun changement')
        return
    require(doc.state=='APPLIED' and api.next_profile_state(doc.state,'IN_REVIEW'),'Transition non admise')
    require(tuple(row) in candidates(f),'Compte ou dossier à vérifier')
    require(not f.db.exists(E,event) and not f.db.exists(N,{'profile':pid,'kind':'IN_REVIEW'}),'Historique déjà présent')
    (folder/'avant.json').write_text(doc.as_json(),encoding='utf-8')
    # Reprise ponctuelle de la présélection salariée, strictement limitée à IN_REVIEW.
    doc.state='IN_REVIEW'
    doc.save()
    key=api._log('PROFILE',pid,'IN_REVIEW',reviewer)
    require(isinstance(key,str) and len(key)==36,'Identifiant événement absent')
    notices.stage_notice(doc,'IN_REVIEW',key)
    require(f.db.exists(E,dict(event,event_id=key,actor=reviewer)) and f.db.exists(N,dict(notice,event_key=key,candidate_user=user)),'Journal ou notification à vérifier')
    require(tuple(f.db.get_value(P,pid,['state','engagement','candidate_user','track']))==('IN_REVIEW',kind,user,track),'État non confirmé')
    check_first()
    f.db.commit()
    print('00278 indépendant inchangé | 00279 salarié EN ÉTUDE | notification retenue')
    print('2 dossiers en étude | aucun examen validé | aucune habilitation accordée')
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
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix='salarie-'))
        print('Sauvegarde privée',folder)
        try:run(f,folder)
        except Exception as e:
            f.db.rollback()
            (folder/'incident.log').write_text(traceback.format_exc())
            print('Arrêt',type(e).__name__,str(e)[:110] if type(e)==ValueError and e.__traceback__ and traceback.extract_tb(e.__traceback__)[-1].name=='require' else 'Voir incident.log')
            print('Origine',[(Path(x.filename).name,x.name,x.lineno) for x in traceback.extract_tb(e.__traceback__)[-8:]])
            return 1
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
