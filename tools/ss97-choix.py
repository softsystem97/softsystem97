"""Reprise interactive locale des candidatures. Aucun navigateur, aucun accès accordé."""
import os,sys,json,tempfile,unicodedata,traceback
from pathlib import Path
from uuid import uuid4
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
A='SS97 Technician Application'
P='SS97 Technician Profile'
E='SS97 Technician OS Event'
FIELDS=['name','modified','recruitment_status','technician_active','technician_type','portal_user','email_id','contract_type']
TRACKS={'standard':'L2','n2':'L2','l2':'L2','banque':'BANK','n3':'BANK','bank':'BANK','n4':'CYBER','cyber':'CYBER'}
def safe(v):
    return ''.join(c for c in str(v or 'vide') if c.isprintable())[:140]
def norm(v):return str(v or '').strip().casefold()
def key(d):return tuple(str(d.get(k)) for k in FIELDS)
def eligible(d):return d.get('recruitment_status')=='Technicien actif' and str(d.get('technician_active'))=='1'
def choose(d,ask=input):
    print('\nDossier',safe(d['name']),'| Filière',safe(d['technician_type']),'| Contrat enregistré',safe(d['contract_type']))
    while True:
        val=ask('Type vérifié pour ce profil : 1 indépendant / 2 salarié / 0 inconnu, passer / Q terminer > ').strip().lower()
        if val in ('','0','q','1','2'):return {'1':'FREELANCE','2':'EMPLOYEE','q':'STOP'}.get(val)
        print('Choix invalide.')
def check(f,d,lock=False):
    db=f.db
    user=d.get('portal_user')
    mail=norm(d.get('email_id'))
    track=TRACKS.get(norm(d.get('technician_type')))
    if not track:return 'Filière absente ou ambiguë'
    if not user or not mail:return 'Compte ou e-mail manquant'
    acc=db.get_value('User',user,['name','email','enabled','user_type'],as_dict=True,for_update=lock)
    if not acc or not acc.enabled or acc.user_type!='Website User' or norm(acc.email)!=mail or acc.name in ('Guest','Administrator'):
        return 'Compte web ou adresse à vérifier'
    if db.get_value(P,{'candidate_user':acc.name},'name',for_update=lock):return 'Profil déjà présent'
    if set(f.get_roles(acc.name))-{'All','Guest','Website User','Candidat SS97'}:return 'Rôles à vérifier'
    dup=db.sql("SELECT name FROM `tabSS97 Technician Application` WHERE portal_user=%s OR email_id=%s ORDER BY name"+(' FOR UPDATE' if lock else ''),(acc.name,mail))
    if len(dup)!=1 or dup[0][0]!=d['name']:return 'Compte lié à plusieurs dossiers'
    return None
def process(f,folder,ask=input):
    db=f.db
    if not all(db.table_exists(t) for t in (A,P,E)):raise RuntimeError('Table requise absente')
    rows=[d for d in f.get_all(A,fields=FIELDS,order_by='name asc',limit_page_length=0) if eligible(d)]
    print('Dossiers concordants :',len(rows))
    if len(rows)>5:raise RuntimeError('Périmètre modifié')
    f.flags.mute_emails=True
    created=errors=0
    for i,d in enumerate(rows,1):
        try:
            reason=check(f,d)
            db.rollback()
            if reason:
                print(safe(d['name']),reason)
                continue
            mode=choose(d,ask)
            if mode=='STOP':break
            if not mode:continue
            live=db.get_value(A,d['name'],FIELDS,as_dict=True,for_update=True)
            if not live or key(live)!=key(d) or not eligible(live):raise RuntimeError('Dossier modifié')
            reason=check(f,live,True)
            if reason:
                db.rollback()
                print(reason)
                continue
            pid=str(uuid4())
            audit=folder/(pid+'.json')
            audit.write_text(json.dumps(dict(dossier=d['name'],profil=pid,engagement=mode,acteur=f.session.user),ensure_ascii=False))
            profile=f.get_doc(dict(doctype=P,profile_id=pid,candidate_user=live['portal_user'],track=TRACKS[norm(live['technician_type'])],engagement=mode,state='APPLIED',applied_at=f.utils.now_datetime())).insert()
            f.get_doc(dict(doctype=E,event_id=str(uuid4()),entity_type='PROFILE',entity_id=profile.name,action='APPLIED',actor=f.session.user,occurred_at=f.utils.now_datetime())).insert()
            if db.get_value(P,profile.name,'state')!='APPLIED':raise RuntimeError('État inattendu')
            db.commit()
            created+=1
            print('Profil en attente enregistré',safe(d['name']))
        except (KeyboardInterrupt,EOFError):
            db.rollback()
            break
        except Exception as e:
            db.rollback()
            errors+=1
            (folder/f'erreur-{i}.log').write_text(traceback.format_exc())
            print('Dossier',i,'interrompu',type(e).__name__)
    print('FIN | créés',created,'| profils total',db.count(P),'| dossiers en erreur',errors,'| aucune habilitation accordée')
    return int(bool(errors))
def main():
    os.umask(0o077)
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        if f.local.site!=SITE or f.conf.get('db_host') not in ('localhost','127.0.0.1','::1','',None) or f.db.sql('SELECT DATABASE()')[0][0]!=f.conf.db_name:sys.exit('Site local à vérifier')
        for p in ROOT.glob('*/site_config.json'):
            if p.parent.name!=SITE and json.loads(p.read_text()).get('db_name')==f.conf.db_name:sys.exit('Base partagée')
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix='choix-'))
        print('Journal privé',folder)
        return process(f,folder)
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
