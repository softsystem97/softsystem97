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
def active(c):return isinstance(c,dict) and c.get('enabled') is True
def replace_file(path,old,new):
    require(not path.is_symlink() and path.read_bytes()==old,'Configuration modifiée')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        out.write(new);out.flush();os.fsync(out.fileno())
    try:
        require(path.read_bytes()==old,'Configuration modifiée')
        os.replace(out.name,path)
    finally:Path(out.name).unlink(missing_ok=True)
KEY='ss97_technician_exams'
def run(f,folder,ask=input):
    from softsystem97.technician_exams import api as ex
    from softsystem97.technician_os import api as tech
    tech._enabled()
    admin=tech._manager()
    require(admin==f.session.user and 'System Manager' in f.get_roles(admin),'Responsable requis')
    cfg=ROOT/SITE/'site_config.json'
    raw=cfg.read_bytes()
    base=f.conf.get(KEY) or {}
    require(isinstance(base,dict),'Configuration examens invalide')
    print('Examens actuellement activés',active(base))
    f.conf[KEY]=dict(base,enabled=True)
    ex._enabled()
    good={}
    for code,label in [('L2','N2'),('BANK','N3'),('CYBER','N4')]:
        required=ex.TRACKS[code].question_count
        rows=f.get_all(ex.QUESTION,filters={'track':code,'is_active':1},fields=['prompt','options_json','correct_option','category'],limit_page_length=501)
        invalid=0
        for r in rows:
            try:ex.validate_question(r.prompt,r.options_json,r.correct_option,r.category or '')
            except (TypeError,ValueError,AttributeError):invalid+=1
        good[code]=required<=len(rows)<=500 and invalid==0
        print(label,'questions actives',len(rows),'minimum',required,'invalides',invalid)
    root=Path(tech.__file__).resolve().parents[1]
    page=root/'www/ss97-tech-os.html'
    js=ROOT/'assets/softsystem97/js/ss97_tech_os.js'
    ui=page.is_file() and 'tech-exam-start' in page.read_text() and js.is_file() and 'start_exam' in js.read_text()
    print('Bouton examen et script présents',ui)
    ok=True
    seen=set()
    for ref,kind in [('SS97-TECH-00278','FREELANCE'),('SS97-TECH-00279','EMPLOYEE')]:
        user=f.db.get_value(A,ref,'portal_user')
        require(user and user not in seen|{admin,'Administrator','Guest'} and f.db.get_value('User',user,'user_type')=='Website User' and f.db.get_value('User',user,'enabled'),'Compte inattendu')
        seen.add(user)
        profile=f.db.get_value(P,{'candidate_user':user},['track','state','engagement'])
        require(profile and tuple(profile)==('L2','IN_REVIEW',kind),'Dossier à vérifier')
        tries=f.db.count(ex.ATTEMPT,{'candidate_user':user,'track':'L2'})
        print(ref,'tentatives enregistrées',tries)
        if tries:ok=False
        try:
            f.set_user(user)
            catalog=ex.get_catalog()
            tracks=[x['code'] for x in catalog['tracks']]
            print(ref,'catalogue N2 seul',tracks==['L2'])
            if tracks!=['L2']:ok=False
            ex._require_selected_track(user,'L2')
            for other in ['BANK','CYBER']:
                try:ex._require_selected_track(user,other)
                except f.PermissionError:continue
                ok=False
                print('Accès hors filière à corriger')
        except f.PermissionError:
            print(ref,'accès refusé par le module examen, vérifier les rôles candidats et la version')
            ok=False
        finally:f.set_user(admin)
    f.db.rollback()
    require(good['L2'] and ui and ok,'Préparation N2 incomplète. Aucun réglage modifié.')
    if not active(base):
        require(f.db.count(P,{'state':'IN_REVIEW'})==2,'Autres candidats en étude à vérifier')
        if ask('Activer les examens pour tous les candidats admissibles du site test uniquement ? O/N > ').strip().upper()!='O':
            print('Activation annulée');return
        settings=json.loads(raw)
        settings[KEY]=dict(base,enabled=True)
        changed=(json.dumps(settings,indent=2,ensure_ascii=False)+'\n').encode()
        (folder/'config-avant.json').write_bytes(raw)
        replace_file(cfg,raw,changed)
        require(active(json.loads(cfg.read_bytes()).get(KEY)),'Relire la configuration')
    print('Configuration examens active | aucune tentative lancée')
    print('http://ss97-test.localhost:8000/ss97-tech-os')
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
        folder=Path(tempfile.mkdtemp(dir=ROOT/SITE/'private',prefix='examen-'))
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
