"""SS97 : entraînement local hors examen, contrôles d'accès sans modification."""
import json,os,random,sys,inspect
from pathlib import Path
SITE='ss97-test.localhost'
ROOT=Path.home()/'frappe-bench/sites'
def exercises():
    r=random.SystemRandom()
    n=r.randint(3,14)
    rows=[
    ('Sur un poste Windows, quelle commande affiche la configuration IP détaillée ?','ipconfig /all','ping localhost','hostname','whoami'),
    ('Une adresse 169.254.x.x apparaît au lieu de celle du réseau habituel. Quel service vérifier en priorité ?','DHCP','SMTP','NTP','IMAP'),
    ('Un site répond par adresse IP mais son nom ne se résout pas. Quel service vérifier ?','DNS','DHCP','SMB','NTP'),
    ('Quelle commande vérifie la résolution du nom serveur.exemple.test ?','nslookup serveur.exemple.test','ipconfig /release','net use','whoami'),
    ('Quel équipement relaie les paquets vers un autre réseau IP ?','Routeur','Concentrateur USB','Répéteur passif','Panneau de brassage'),
    ('Quel masque IPv4 correspond à un préfixe /24 ?','255.255.255.0','255.255.0.0','255.255.255.128','255.255.255.252'),
    ('Quelle commande Windows affiche les sauts réseau vers une destination ?','tracert','tasklist','gpresult','nslookup'),
    (f'Un volume contient {n} fichiers de 4 Gio chacun. Quel est le total en Gio ? ',str(n*4),str(n+4),str(n*8),str(n*4+1)),
    ('Quel outil Windows affiche les événements système horodatés ?','Observateur d’événements','Explorateur de fichiers','Gestion des disques','Planificateur de tâches'),
    ('Où vérifier la file de documents en attente pour une imprimante ?','File d’impression','Gestion des utilisateurs','Paramètres graphiques','Historique du navigateur'),
    ('Quel composant conserve les données après extinction du poste ?','SSD','Mémoire vive','Cache L1','Registre du processeur'),
    ('Quel outil permet de voir le processus qui consomme le plus de mémoire sous Windows ?','Gestionnaire des tâches','Gestion des disques','Bloc-notes','Gestionnaire de périphériques'),
    ('Comment vérifier qu’une sauvegarde est exploitable ?','Restaurer un échantillon dans un emplacement isolé et le contrôler','Lire seulement le nom du fichier','Vérifier uniquement sa date','Consulter seulement sa taille'),
    ('Avant une assistance à distance sur le poste du client, que faut-il obtenir ?','Un accord explicite pour cette intervention','Son mot de passe personnel','Son code de validation bancaire','Un accès permanent'),
    ('Quel élément doit rester hors du compte rendu de dépannage ?','Mot de passe du client','Heure du dépannage','Symptôme observé','Résultat des tests'),
    ('Un périphérique USB fonctionne sur un autre ordinateur. Quel test simple effectuer sur le premier ?','Essayer un autre port USB compatible','Réinstaller le système','Effacer le disque','Modifier le DNS'),
    ('Quel outil Windows montre les périphériques avec un pilote en erreur ?','Gestionnaire de périphériques','Moniteur de ressources','Gestion des disques','Explorateur de fichiers'),
    ('Quel protocole sert normalement à consulter une page web chiffrée ?','HTTPS','SMTP','DHCP','TFTP'),
    ('Une anomalie disparaît après correction. Que faire avant de clôturer le ticket ?','Reproduire le scénario initial et confirmer le résultat','Supprimer les journaux','Réinitialiser tous les postes','Désactiver les sauvegardes'),
    ('Quel renseignement aide le plus à retrouver une panne intermittente dans les journaux ?','Heure exacte avec fuseau et message observé','Couleur du boîtier','Numéro de bureau seul','Marque du clavier seule')]
    r.shuffle(rows)
    for prompt,*opts in rows:
        answer=opts[0];r.shuffle(opts)
        yield prompt,dict(zip('ABCD',opts)),'ABCD'[opts.index(answer)]
def training(ask=input):
    score=0
    for i,(prompt,opts,key) in enumerate(exercises(),1):
        print(f'\n{i}/20  {prompt}')
        for k,v in opts.items():print(k,v)
        while True:
            x=ask('A/B/C/D ou Q pour quitter > ').strip().upper()
            if x in ('Q',''):return print('Entraînement quitté, aucun enregistrement.')
            if x in opts:break
        score+=int(x==key)
        print('Correct' if x==key else 'Réponse attendue : '+opts[key])
    print('Entraînement terminé',score,'/ 20 | aucun résultat officiel')
def inspect_site(f):
    from softsystem97.technician_exams import api as ex
    from softsystem97.technician_os import api as tech
    tech._enabled()
    base=Path(tech.__file__).resolve().parents[1]
    page=base/'www/ss97-tech-os.html'
    src=base/'public/js/ss97_tech_os.js'
    asset=ROOT/'assets/softsystem97/js/ss97_tech_os.js'
    for label,p,key in [('Page',page,'tech-exam-start'),('JS source',src,'start_exam'),('JS servi sur disque',asset,'start_exam')]:
        print(label,'absent' if not p.is_file() else ('présent' if key in p.read_text(errors='replace') else 'ancienne version'))
    print('Contrôle filière disponible',hasattr(ex,'_require_selected_track'))
    print('Révision salariée intégrée','EMPLOYEE' in inspect.getsource(tech.review_profile))
    for code in ('L2','BANK','CYBER'):
        total=f.db.count(ex.QUESTION,{'track':code})
        live=f.db.count(ex.QUESTION,{'track':code,'is_active':1})
        print(code,'actives',live,'inactives',total-live,'requises',ex.TRACKS[code].question_count)
    admin=f.session.user
    key='ss97_technician_exams'
    prev=f.conf.get(key)
    try:
        f.conf[key]=dict(prev or {},enabled=True)
        for ref in ('SS97-TECH-00278','SS97-TECH-00279'):
            user=f.db.get_value('SS97 Technician Application',ref,'portal_user')
            if not user or user in ('Administrator',admin,'Guest') or f.db.get_value('User',user,'user_type')!='Website User' or not f.db.get_value('User',user,'enabled'):continue
            if not f.db.exists('SS97 Technician Profile',{'candidate_user':user,'track':'L2','state':'IN_REVIEW'}):continue
            try:
                f.set_user(user)
                roles=set(f.get_roles(user))
                print(ref,'SS97 Candidate' in roles,'(SS97 Candidate)', 'Candidat SS97' in roles,'(Candidat SS97)')
                if hasattr(tech,'_can_apply'):print('Éligible portail',bool(tech._can_apply(user)))
                stage='catalogue'
                catalog=ex.get_catalog()
                print('N2 seul', [x['code'] for x in catalog['tracks']]==['L2'])
                if hasattr(ex,'_require_selected_track'):
                    stage='filière';ex._require_selected_track(user,'L2')
            except f.PermissionError as e:
                tb=e.__traceback__
                while tb:
                    if Path(tb.tb_frame.f_code.co_filename).resolve()==Path(ex.__file__).resolve():stage=tb.tb_frame.f_code.co_name+' ligne '+str(tb.tb_lineno)
                    tb=tb.tb_next
                print('Refus dans',stage)
            finally:f.set_user(admin)
    finally:f.conf[key]=prev
def main():
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        if f.local.site!=SITE or f.conf.get('db_host') not in ('','localhost','127.0.0.1','::1',None) or 'System Manager' not in f.get_roles(f.session.user):sys.exit('Site local et responsable requis')
        try:inspect_site(f)
        except Exception as e:print('Inspection incomplète',type(e).__name__)
    finally:
        f.db.rollback();f.destroy()
    print('Aucune écriture de profil, rôle, question ou tentative.')
    if input('Lancer l’entraînement N2 hors examen officiel ? O/N > ').strip().upper()=='O':training()
if __name__=='__main__':main()
