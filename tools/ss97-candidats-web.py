"""Reprise interactive locale des candidatures. Aucun navigateur, aucun accès accordé."""
import os,sys,json,tempfile,unicodedata,traceback
from pathlib import Path
from uuid import uuid4
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench'/'sites'
A='SS97 Technician Application'
P='SS97 Technician Profile'
E='SS97 Technician OS Event'
FIELDS=['name','modified','recruitment_status','technician_active','technician_type','portal_user','email_id','contract_type','email_verified']
TRACKS={'standard':'L2','n2':'L2','l2':'L2','banque':'BANK','n3':'BANK','bank':'BANK','n4':'CYBER','cyber':'CYBER'}
def safe(v):
    return ''.join(c for c in str(v or 'vide') if c.isprintable())[:140]
def norm(v):return str(v or '').strip().casefold()
def key(d):return tuple(str(d.get(k)) for k in FIELDS)
def eligible(d):return d.get('recruitment_status')=='Technicien actif' and str(d.get('technician_active'))=='1'
def choose(d,ask=input):
    print('\nDossier',safe(d['name']),'| Filière',safe(d['technician_type']),'| Contrat enregistré',safe(d.get('contract_type')))
    while True:
        val=ask('Type vérifié pour ce profil : 1 indépendant / 2 salarié / 0 inconnu, passer / Q terminer > ').strip().lower()
        if val in ('','0','q','1','2'):return {'1':'FREELANCE','2':'EMPLOYEE','q':'STOP'}.get(val)
        print('Choix invalide.')
def inspect_account(f,d,lock=False):
    db=f.db
    old=d.get('portal_user')
    mail=norm(d.get('email_id'))
    stop=[]
    if not TRACKS.get(norm(d.get('technician_type'))):stop.append('filière inconnue')
    if not mail or '@' not in mail:return None,False,['adresse absente ou invalide']
    if not old:return None,False,['aucun compte lié']
    suffix=' FOR UPDATE' if lock else ''
    data=db.sql("SELECT name,email,enabled,user_type FROM tabUser WHERE name=%s OR email=%s ORDER BY name"+suffix,(old,mail),as_dict=True)
    links=[x for x in data if norm(x['name'])==norm(old)]
    matches=[x for x in data if norm(x['email'])==mail]
    if len(matches)!=1:stop.append('aucun compte avec cet e-mail' if not matches else 'e-mail partagé')
    if len(links)>1:return None,False,['plusieurs comptes liés']
    change=False
    if links:
        acc=links[0]
        if norm(acc['email'])!=mail:stop.append('adresse du compte différente')
        elif acc['name']!=old:
            change=True
    elif len(matches)==1 and norm(old)==mail and str(d.get('email_verified'))=='1':
        acc=matches[0]
        change=True
    else:
        return None,False,stop+['ancien identifiant introuvable, rapprochement non confirmé']
    user=acc['name']
    if user in ('Guest','Administrator'):return None,False,['compte réservé']
    if not acc['enabled']:stop.append('compte désactivé')
    if acc['user_type']!='Website User':stop.append('type de compte : '+safe(acc['user_type']))
    if db.get_value(P,{'candidate_user':user},'name',for_update=lock):stop.append('profil déjà présent')
    if stop:return user,change,stop
    if change:return user,change,['lien différent, aucune modification']
    assigned=set(f.get_roles(user))
    if 'SS97 Candidate' not in assigned:return user,False,['hors du groupe SS97 Candidate']
    role=db.get_value('Role','SS97 Candidate',['name','disabled','desk_access'],as_dict=True,for_update=lock)
    if not role or role['disabled'] or role['desk_access']:
        return user,False,['rôle candidat non disponible ou donnant accès au bureau']
    roles=sorted(assigned-{'All','Guest','Website User','Candidat SS97','SS97 Candidate'})
    if roles:stop.append('rôles hors parcours candidat : '+', '.join(safe(x) for x in roles))
    apps=db.sql("SELECT name FROM `tabSS97 Technician Application` WHERE portal_user IN (%s,%s) OR email_id=%s ORDER BY name"+suffix,(user,old,mail))
    if [x[0] for x in apps]!=[d['name']]:stop.append('liaison multiple à vérifier')
    if change and str(d.get('email_verified'))!='1':stop.append('adresse non vérifiée')
    return user,change,stop
def process(f,folder,ask=input):
    db=f.db
    if not all(db.table_exists(t) for t in (A,P,E)):raise RuntimeError('Table requise absente')
    rows=[d for d in f.get_all(A,fields=FIELDS,order_by='name asc',limit_page_length=0) if eligible(d)]
    total=db.count(P)
    print('Profils avant',total)
    print('Sélection des candidats web sans changement de rôle')
    if len(rows)>5:raise RuntimeError('Périmètre modifié')
    f.flags.mute_emails=True
    created=errors=held=0
    pool=[]
    for d in rows:
        user,change,reason=inspect_account(f,d)
        if reason:print(safe(d['name']),'|',', '.join(reason))
        else:pool.append(d)
    db.rollback()
    print('Candidats web admissibles',len(pool))
    if len(pool)>2:raise RuntimeError('Plus de deux comptes, revue nécessaire')
    for i,d in enumerate(pool,1):
        try:
            user,change,reason=inspect_account(f,d)
            db.rollback()
            if reason:
                held+=1
                print(safe(d['name']),'|',' ; '.join(reason))
                (folder/f'revue-{i}.json').write_text(json.dumps({'dossier':d['name'],'motifs':reason},ensure_ascii=False))
                continue
            mode=choose(d,ask)
            if mode=='STOP':break
            if not mode:
                held+=1
                continue
            live=db.get_value(A,d['name'],FIELDS,as_dict=True,for_update=True)
            if not live or key(live)!=key(d) or not eligible(live):raise RuntimeError('Dossier modifié')
            new_user,new_change,reason=inspect_account(f,live,True)
            if (user,change)!=(new_user,new_change):raise RuntimeError('Identité modifiée')
            if reason:
                db.rollback()
                print(reason)
                continue
            pid=str(uuid4())
            audit=folder/(pid+'.json')
            audit.write_text(json.dumps(dict(dossier=d['name'],profil=pid,engagement=mode,acteur=f.session.user),ensure_ascii=False))
            profile=f.get_doc(dict(doctype=P,profile_id=pid,candidate_user=user,track=TRACKS[norm(live['technician_type'])],engagement=mode,state='APPLIED',applied_at=f.utils.now_datetime())).insert()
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
    print('FIN | créés',created,'| passés',held,'| profils total',db.count(P),'| dossiers en erreur',errors,'| aucune habilitation accordée')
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
