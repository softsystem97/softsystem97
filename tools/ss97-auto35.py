HTML = '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Parc automobile · Soft System 97</title>\n<style>\n*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#182b43;font:16px/1.5 system-ui}main,header>div{max-width:1080px;margin:auto;padding:20px}header{background:#10263b;color:white}header>div,.bar,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}a{color:#74ead1}h1{font-size:clamp(26px,5vw,39px);letter-spacing:-1px;margin:18px 0 4px}p{margin:5px 0 15px}small{color:#52657b;display:block}button,input,select{font:inherit;border:1px solid #cbd6de;border-radius:10px;padding:10px 14px;background:white;color:inherit;max-width:100%}button{cursor:pointer}button:hover,button[aria-pressed=true],.primary{background:#125953;color:white}nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:10px;margin:16px 0 25px}nav button{text-align:left}nav b{display:block;font-size:30px}.row{display:grid;grid-template-columns:1.6fr 1fr 1fr auto;background:white;border-bottom:1px solid #e5ebef;padding:14px}.row span{font-size:14px;font-weight:600}.late{color:#b63716}dialog{border:none;border-radius:16px;color:inherit;width:min(440px,94%);padding:24px}dialog::backdrop{background:#10263b99}dialog button{margin:8px 4px 0 0}#list{border-radius:14px;overflow:hidden}#result{margin:12px 0}label{display:block;margin:10px 0}@media(max-width:640px){.row{grid-template-columns:1fr auto;font-size:14px}.bar input{width:100%}nav{grid-template-columns:1fr 1fr}nav button:first-child{grid-column:span 2}}\n</style>\n<header><div><strong>SOFT SYSTEM 97\u3000/\u3000AUTO</strong><a href="/portail-client">Retour au portail</a></div></header>\n<main><small>GUADELOUPE\u3000 /\u3000 PARC DE DÉMONSTRATION</small><h1>Mes 35 véhicules</h1>\n<p>Données fictives · Heure de Guadeloupe · Aucun GPS ni commande à distance. Les changements restent dans cet onglet jusqu’au rechargement.</p>\n<nav aria-label="Filtrer le parc"></nav>\n<div class="bar"><input id="q" type="search" placeholder="Modèle ou référence" aria-label="Rechercher"><button id="reset">Réinitialiser la démo</button></div>\n<div id="result" role="status"></div><section id="list"></section>\n<dialog><form method="dialog"><div class="bar"><b id="car"></b><button>Fermer</button></div></form><p id="detail"></p><div id="actions"></div></dialog></main>\n<script>\nconst $=s=>document.querySelector(s), names=[\'Tout le parc\',\'En location\',\'Disponibles\',\'En retard\',\'En entretien\'], states=[\'\',\'En location\',\'Disponible\',\'En retard\',\'En entretien\'], hour=3600000;\nlet fleet,filter=0;\nfunction reset(){\n fleet=Array.from({length:35},(_,i)=>({id:\'AUTO-\'+String(i+1).padStart(2,\'0\'),model:[\'Renault Clio\',\'Peugeot 208\',\'Dacia Sandero\',\'Renault Captur\',\'Citroën C3\'][i%5],due:i<25?Date.now()+(i+1)*hour:i>=30&&i<33?Date.now()-(i-29)*hour:null,service:i>=33}));\n filter=0;$(\'#q\').value=\'\';render()\n}\nconst state=v=>v.service?4:!v.due?2:v.due<=Date.now()?3:1;\nconst due=v=>v.due?new Date(v.due).toLocaleString(\'fr-FR\',{timeZone:\'America/Guadeloupe\',day:\'2-digit\',month:\'2-digit\',hour:\'2-digit\',minute:\'2-digit\'}):\'—\';\nfunction render(){\n $(\'nav\').replaceChildren();names.forEach((s,i)=>{\n let b=document.createElement(\'button\');b.innerHTML=s+\'<b>\'+fleet.filter(v=>!i||state(v)===i).length+\'</b>\';b.setAttribute(\'aria-pressed\',i===filter);b.onclick=()=>{filter=i;render();$(\'nav\').children[i].focus()};$(\'nav\').append(b)});\n let rows=fleet.filter(v=>(!filter||state(v)===filter)&&(v.id+\' \'+v.model).toLowerCase().includes($(\'#q\').value.trim().toLowerCase())).sort((a,b)=>(a.due||Infinity)-(b.due||Infinity));\n $(\'#result\').textContent=rows.length+\' résultat(s) · Retours les plus urgents en premier\';$(\'#list\').replaceChildren();\n for(const v of rows){let r=document.createElement(\'article\');r.className=\'row\';r.innerHTML=\'<div><b>\'+v.model+\'</b><small>\'+v.id+\'</small></div><span class="\'+(state(v)===3?\'late\':\'\')+\'">\'+states[state(v)]+\'</span><div><small>Retour prévu</small>\'+due(v)+\'</div><button>Gérer</button>\';r.querySelector(\'button\').onclick=()=>manage(v);$(\'#list\').append(r)}\n}\nfunction manage(v){\n const d=$(\'dialog\'),a=$(\'#actions\');$(\'#car\').textContent=v.model+\' · \'+v.id;$(\'#detail\').textContent=states[state(v)]+(v.due?\' · Retour prévu le \'+due(v):\'\');a.replaceChildren();\n function action(label,fn){let b=document.createElement(\'button\');b.textContent=label;b.onclick=()=>{fn();d.close();render()};a.append(b)}\n if(!v.service){a.innerHTML=\'<label>Durée en heures <select><option>4</option><option selected>24</option><option>48</option><option>72</option></select></label>\';action(v.due?\'Prolonger\':\'Démarrer une location\',()=>v.due=(v.due||Date.now())+Number(a.querySelector(\'select\').value)*hour);a.querySelector(\'button\').className=\'primary\'}\n if(v.due)action(\'Enregistrer le retour\',()=>v.due=null);else action(v.service?\'Terminer l’entretien\':\'Mettre en entretien\',()=>v.service=!v.service);d.showModal()\n}\n$(\'#q\').oninput=render;$(\'#reset\').onclick=reset;reset();setInterval(()=>{if(!$(\'dialog\').open&&!document.querySelector(\'main button:focus\'))render()},60000)\n</script></html>\n'
JS = "(()=>{\n if(location.hostname!=='ss97-test.localhost'||location.pathname.replace(/\\/$/,'')!=='/portail-client')return;\n function attach(){\n const title=[...document.querySelectorAll('h1,h2,h3,h4')].find(x=>x.textContent.trim().toLowerCase()==='nos services');\n const zone=document.querySelector('#services')||title?.parentElement;\n if(!zone||document.getElementById('ss97-auto-link'))return;\n const link=document.createElement('a');link.id='ss97-auto-link';link.href='/assets/softsystem97/ss97-auto35.html';link.textContent='Gestion automobile · Démo 35 véhicules →';\n const style=document.createElement('style');style.textContent=`\n #ss97-auto-link{display:block;position:relative;background:#106057;color:#fff;padding:16px 20px;margin:18px auto;border-radius:12px;font:600 17px/1.5 system-ui;max-width:1060px}\n [data-ss97-services]{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(min(100%,275px),1fr))!important;gap:20px!important;height:auto!important;grid-auto-rows:auto!important;grid-template-rows:none!important}\n [data-ss97-services]>:is(.ss-carte,.service-card,.ss-service-card){position:relative!important;inset:auto!important;transform:none!important;grid-area:auto!important;height:auto!important;min-height:155px!important;margin:0!important;overflow-wrap:anywhere}\n [data-ss97-services]>:is(.ss-carte,.service-card,.ss-service-card) :is(h2,h3,h4,p){position:static!important;height:auto!important;line-height:1.45!important;white-space:normal!important;margin:6px 0!important}\n `;document.head.append(style);\n for(const c of zone.querySelectorAll('.ss-carte,.service-card,.ss-service-card')){\n const g=c.parentElement;if(g.children.length>=2&&[...g.children].every(x=>x.matches('.ss-carte,.service-card,.ss-service-card')))g.dataset.ss97Services='1'\n }\n const grid=zone.querySelector('[data-ss97-services]');if(grid)grid.before(link);else if(title)title.after(link);else zone.before(link)\n }\n if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',attach);else attach();\n window.addEventListener('load',attach);setTimeout(attach,2500)\n})();\n"
AUDIT = 'import frappe\nfrom collections import Counter\nimport socket, json\nfrom urllib.parse import urlparse\nfrom pathlib import Path\nsite="ss97-test.localhost"\ncfg={}\nfor p in (Path("common_site_config.json"),Path(site)/"site_config.json"):\n    if p.exists(): cfg.update(json.loads(p.read_text()))\nfor key,host,port in [(\'Web\',\'127.0.0.1\',8000),(\'SQL\',cfg.get(\'db_host\') or \'localhost\',int(cfg.get(\'db_port\') or 3306))]+[(k,urlparse(cfg[k]).hostname,urlparse(cfg[k]).port) for k in (\'redis_cache\',\'redis_queue\',\'redis_socketio\') if cfg.get(k)]:\n    try:\n        with socket.create_connection((host,port),2):print(key,port,\'TCP OK\')\n    except Exception as e: print(key,port,type(e).__name__,\'Vérifier le service ou la configuration locale\')\ntry:\n    frappe.init(site=site)\n    frappe.connect()\n    for dt in [\'Issue\',\'SS97 Technician Application\',\'SS97 Technician Profile\',\'SS97 Remote Session\',\'SS97 Remote Event\',\'SS97 Ticket Bridge Event\',\'Payment Request\',\'Payment Entry\',\'Sales Invoice\']:\n        if not frappe.db.exists(\'DocType\',dt):\n            print(dt,\'absent\');continue\n        print(dt,frappe.db.count(dt))\n        if dt.startswith(\'SS97 Technician\'):\n            fields=[x for x in (\'track\',\'state\',\'status\') if frappe.get_meta(dt).has_field(x)]\n            if fields:\n                print(fields,dict(Counter(tuple(r.get(x) for x in fields) for r in frappe.get_all(dt,fields=fields,limit_page_length=0))))\n    print(\'Affectations ouvertes / tickets clos ou résolus / comptes absents ou désactivés / tickets absents / total à examiner\')\n    rows=frappe.db.sql("""SELECT i.status,u.enabled,i.name FROM tabToDo t\n        LEFT JOIN tabIssue i ON i.name=t.reference_name\n        LEFT JOIN tabUser u ON u.name=t.allocated_to\n        WHERE t.reference_type=\'Issue\' AND t.status=\'Open\'""")\n    flags=[(s in (\'Closed\',\'Resolved\'),not enabled,not name) for s,enabled,name in rows]\n    print(len(rows),*[sum(f[i] for f in flags) for i in range(3)],sum(any(f) for f in flags))\n    if frappe.db.exists(\'DocType\',\'Server Script\'):\n        print(\'Scripts Bridge actifs\',frappe.db.count(\'Server Script\',{\'name\':[\'like\',\'%Bridge%\'],\'disabled\':0}))\nexcept Exception as e:\n    print(\'Contrôle incomplet\',type(e).__name__,getattr(e,\'errno\',None))\n    raise SystemExit(1)\nfinally:\n    frappe.destroy()\n'
import sys, subprocess, shutil, tempfile, os, ast, hashlib, json
from pathlib import Path
bench=Path.home()/'frappe-bench'
site='ss97-test.localhost'
sites=bench/'sites'
private=sites/site/'private'
app=bench/'apps/softsystem97/softsystem97'
hooks=app/'hooks.py'
public=app/'public'
targets=[hooks,public/'ss97-auto35.html',public/'js/ss97-auto35.js']
def digest(data): return hashlib.sha256(data).hexdigest()
def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    os.chmod(f.name,path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(f.name,path)
def restore(folder):
    for i,p in enumerate(targets):
        old=folder/str(i)
        if old.exists():write(p,old.read_bytes())
        else:p.unlink(missing_ok=True)
def install():
    old=hooks.read_bytes()
    marker=b'# SS97 AUTO35 local'
    extra=b'\n# SS97 AUTO35 local\nweb_include_js = list(web_include_js) + ["/assets/softsystem97/js/ss97-auto35.js"]\n'
    data=[old+extra,HTML.encode(),JS.encode()]
    if marker in old:
        if old.endswith(extra) and all(p.exists() and p.read_bytes()==v for p,v in zip(targets[1:],data[1:])):
            print("Déjà installé");return
        sys.exit("Version locale différente, installation interrompue.")
    if any(p.exists() or p.is_symlink() for p in targets[1:]):sys.exit('Fichier automobile existant, arrêt.')
    if not any(isinstance(n,ast.Assign) and any(getattr(t,'id','')=='web_include_js' for t in n.targets) and isinstance(n.value,(ast.List,ast.Tuple)) for n in ast.parse(old).body):sys.exit('Structure de hooks.py à vérifier.')
    compile(data[0],str(hooks),'exec')
    folder=Path(tempfile.mkdtemp(prefix='AUTO35_',dir=private))
    (folder/'0').write_bytes(old)
    (folder/'manifest').write_text(json.dumps(list(map(digest,data))))
    try:
        for i in (1,2,0):write(targets[i],data[i])
    except BaseException:
        restore(folder);raise
    print('Sauvegarde',folder,'\nAnnulation : python3 ~/ss97-auto35.py undo',folder.name)
def main():
    if not (sites/site/'site_config.json').is_file():sys.exit('Site de test absent dans ~/frappe-bench/sites')
    if not (bench/'env/bin/python').exists():sys.exit('Python du bench introuvable')
    mode=sys.argv[1] if len(sys.argv)>1 else 'install'
    if mode=='audit' or mode=='install':
        rc=subprocess.run([bench/'env/bin/python','-c',AUDIT],cwd=sites).returncode
        if mode=='audit':return rc
        if rc:print('Diagnostic partiel. La démo autonome reste disponible dans ~/ss97-auto35.html')
    if not hooks.is_file() or hooks.is_symlink() or not (public/'js').is_dir():sys.exit('Application locale à identifier, aucun fichier du bench modifié.')
    if mode=='install':
        if any(p.name!=site and (p/'site_config.json').is_file() for p in sites.iterdir()):sys.exit('Bench partagé entre plusieurs sites, intégration suspendue.')
        install()
    elif mode=='undo':
        name=sys.argv[2]
        if not name.startswith('AUTO35_') or Path(name).name!=name:sys.exit('Sauvegarde incorrecte')
        folder=private/name
        if [digest(p.read_bytes()) for p in targets]!=json.loads((folder/'manifest').read_text()):sys.exit('Changements ultérieurs détectés, arrêt.')
        restore(folder);print('Restauration terminée')
    else:sys.exit('install, audit ou undo')
    if shutil.which('bench'):
        if subprocess.run(['bench','--site',site,'clear-cache'],cwd=bench).returncode:print('Cache à vider après redémarrage')
    else:print('Après démarrage : bench --site ss97-test.localhost clear-cache')
    print('http://ss97-test.localhost:8000/portail-client')
    print('http://ss97-test.localhost:8000/assets/softsystem97/ss97-auto35.html')
if __name__=='__main__':
    if len(sys.argv)==1:write(Path.home()/'ss97-auto35.html',HTML.encode())
    sys.exit(main())
