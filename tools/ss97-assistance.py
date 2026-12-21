"""Contrôles SS97 10–12. Aucun appel de prise en main ni écriture de session."""
import os,sys,subprocess,shutil,tempfile,html,ast,inspect,traceback
from pathlib import Path
from datetime import datetime,timedelta
from collections import Counter
SITE="ss97-test.localhost"
ROOT=Path.home()/"frappe-bench"/"sites"
def checks(f,out):
    for name in ('ss97_tech_os','ss97_ticket_bridge','ss97_remote_assist'):
        v=f.conf.get(name) or {}
        out[name]=isinstance(v,dict) and v.get('enabled') is True
    b=f.conf.get('ss97_ticket_bridge') or {}
    if isinstance(b,dict):
        out['Compatibilité Bridge déclarée']=b.get('compatibility_confirmed') is True
        out['Distribution automatique configurée']=b.get('auto_dispatch_enabled') is True
    out['Profils marqués ACTIVE']=f.db.count('SS97 Technician Profile',{'state':'ACTIVE'})
    for dt in ['SS97 Remote Session','SS97 Remote Event']:
        out[dt]=f.db.table_exists(dt)
    out['Expiration planifiée dans les hooks']='expire_pending_sessions' in str(f.get_hooks('scheduler_events'))
    from softsystem97.remote import api
    view=ast.parse(inspect.getsource(api._view).strip())
    flags=[val for node in ast.walk(view) if isinstance(node,ast.Dict) for key,val in zip(node.keys,node.values) if isinstance(key,ast.Constant) and key.value=='engine_connected']
    out['Connexion dans la vue locale']='Déclarée inactive en dur' if any(isinstance(v,ast.Constant) and v.value is False for v in flags) else 'À confirmer sur les deux postes'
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
def history(f,out):
    for dt,field in [('SS97 Remote Session','state'),('SS97 Remote Event','event_type')]:
        if not f.db.table_exists(dt):
            out[dt]='Table absente'
            continue
        rows=f.db.sql('SELECT `'+field+'`,COUNT(*) FROM `tab'+dt+'` GROUP BY `'+field+'`')
        out[dt]=sum(n for _,n in rows)
        allowed={'CREATED','CLIENT_READY','CLIENT_APPROVED','DECLINED','ACTIVE','ENDED','ERROR','EXPIRED'}
        for state,n in rows:
            if state in allowed:out[dt+' · '+state]=n
def render(data):
    def esc(x):return html.escape(str(x),quote=True)
    s="""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SS97 · Assistance distante</title>
<style>body{background:#edf3f7;color:#152e43;margin:auto;padding:25px;max-width:880px;font:16px/1.45 system-ui}section{background:white;border-radius:12px;padding:18px;margin:12px 0}div{display:flex;justify-content:space-between;gap:14px;border-bottom:1px solid #eee;padding:7px;flex-wrap:wrap}h2{font-size:19px;color:#0b6562;margin:5px 0 10px}label,textarea{display:block;width:100%;margin:12px 0}button{background:#135c59;color:white;padding:10px;border:none;border-radius:8px}textarea{font:inherit;min-height:110px}@media print{body{padding:0;font-size:12px;background:white}button{display:none}section{break-inside:avoid}textarea{display:none}}</style>
<small>SOFT SYSTEM 97 · SITE DE TEST</small><h1>Assistance distante · Dell et ASUS</h1>
<p>Ce relevé ne prouve aucune prise en main. L’accord sur le portail et l’autorisation sur le poste sont deux étapes distinctes.</p>"""
    s+=esc(datetime.now().astimezone().isoformat(timespec='minutes'))
    for title,values in data.items():
        s+='<section><h2>'+esc(title)+'</h2>'
        for k,v in values.items():
            val=('Oui' if v else 'Non') if isinstance(v,bool) else v
            s+='<div><span>'+esc(k)+'</span><b>'+esc(val)+'</b></div>'
        s+='</section>'
    s+='<section><h2>Fiche de recette manuelle à compléter</h2>'
    for label in ['Ticket de test relié à un technicien habilité','Refus client testé sans ouverture de session','Accord sur le portail enregistré','Autorisation locale donnée sur le poste de test','Connexion et contrôle vérifiés sur les deux postes','Arrêt client vérifié et ancien accès inutilisable','Clôture et rapport vérifiés']:
        s+='<label><input type="checkbox"> '+esc(label)+'</label>'
    return s+"""<p>Notes locales · ne pas saisir de code ou de mot de passe. Imprimer avant de fermer.</p><textarea oninput="document.getElementById('notes').textContent=this.value"></textarea><pre style="white-space:pre-wrap" id="notes"></pre><button onclick="window.print()">Imprimer ou enregistrer en PDF</button></section></html>"""
def main():
    os.umask(0o077)
    os.chdir(ROOT)
    import frappe as f
    f.init(site=SITE)
    f.connect()
    try:
        if f.local.site!=SITE or f.conf.get('db_host') not in (None,'','localhost','127.0.0.1','::1') or f.db.sql('SELECT DATABASE()')[0][0]!=f.conf.db_name:sys.exit('Site local à vérifier')
        folder=Path(tempfile.mkdtemp(prefix='assistance-',dir=ROOT/SITE/'private'))
        report={}
        errors=0
        for title,func in [('10 · Configuration locale',checks),('11 · Accord et refus',consent),('12 · Historique enregistré',history)]:
            print(title)
            out=report[title]={}
            try:
                if func==consent:
                    from softsystem97.remote import logic
                    consent(logic,out)
                else:func(f,out)
            except Exception as exc:
                errors+=1
                out['Contrôle incomplet']=type(exc).__name__
                (folder/(func.__name__+'.log')).write_text(traceback.format_exc())
            finally:f.db.rollback()
            for k,v in out.items():print(k,'=',v)
        path=folder/'assistance.html'
        path.write_text(render(report),encoding='utf-8')
        print('Rapport privé',path)
        explorer=shutil.which('explorer.exe') or '/mnt/c/Windows/explorer.exe'
        if shutil.which('wslpath') and Path(explorer).exists():
            try:
                win=subprocess.check_output(['wslpath','-w',str(path)],text=True).strip()
                subprocess.Popen([explorer,win],cwd='/mnt/c',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except (OSError,subprocess.SubprocessError):print('Ouverture manuelle nécessaire')
        print('FIN | sections incomplètes',errors,'| connexion réelle non testée')
        return int(bool(errors))
    finally:f.destroy()
if __name__=='__main__':sys.exit(main())
