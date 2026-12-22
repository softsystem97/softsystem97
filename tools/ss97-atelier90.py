"""Simulateur de calcul SS97 local, sans accès à la base Frappe."""
from pathlib import Path
import os,json,sys,hashlib,subprocess,time,http.client,threading,random,secrets
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
BASE=Path.home()/'frappe-bench/sites/ss97-test.localhost/private/ss97-kit-test-v1'
PORT=8098
URL=f'http://localhost:{PORT}'
VERSION='SS97-atelier-'+hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
HTML="""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Soft System 97 · Atelier de calcul</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f5;color:#142d37;font:16px/1.5 system-ui}header{background:#102d38;color:white}header div,main{max-width:920px;margin:auto;padding:22px}header div{display:flex;align-items:center;justify-content:space-between}b span{color:#65dfbf}small{font-size:13px}main{padding-top:7vh}h1{font-size:clamp(28px,5vw,43px);letter-spacing:-.04em;line-height:1.13;margin:14px 0}p{color:#476171}em{font:700 12px system-ui;letter-spacing:1.6px;color:#0b705b}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:14px;margin:32px 0}button{cursor:pointer;background:white;padding:18px;border:1px solid #c8d7dc;text-align:left;border-radius:14px;font:600 16px system-ui;color:inherit}button:hover,button:focus-visible{border-color:#008665;box-shadow:0 3px 14px #16856922}button strong{display:block;color:#08765c;font-size:26px;margin-bottom:16px}button small{display:block;margin-top:8px;color:#58717c}.primary{background:#086a56;color:white}.selected{background:#d4f7ed;border:2px solid #0a7960}article{padding:24px;background:white;border-radius:20px;margin-top:22px}progress{width:100%;accent-color:#078866}nav{display:flex;gap:12px;flex-wrap:wrap;justify-content:space-between}button:disabled{opacity:.5;cursor:default}footer{margin-top:42px;border-top:1px solid #c8d7dc;padding-top:16px;color:#506874}#stop{padding:9px 14px;background:transparent;color:white;font-size:13px}
</style>
<header><div><b>SOFT SYSTEM <span>97</span></b><button id="stop">Arrêter le simulateur</button></div></header>
<main><em>ATELIER LOCAL · CALCUL APPLIQUÉ</em><div id="view" aria-live="polite"></div><footer><small>Entraînement libre · Aucun compte requis · Aucun résultat enregistré dans Frappe. Les exercices ne valident aucune qualification.</small></footer></main>
<script>
const v=document.querySelector('#view'),names=['Parc informatique','Opérations bancaires','Suivi des incidents'];
let i,items,answers,session,track;
async function post(path,data){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-SS97':'atelier'},body:JSON.stringify(data)});
 if(!r.ok)throw Error();return r.json()
}
function error(){v.textContent='Session terminée ou indisponible. Recharge la page pour recommencer.'}
function home(){
 v.innerHTML='<h1>Choisis ton entraînement</h1><p>90 exercices de calcul répartis en trois séries. Tu peux revenir sur tes réponses avant la correction.</p><section>'+names.map((n,k)=>'<button data-k="'+k+'"><strong>N'+(k+2)+' ↗</strong>'+n+'<small>'+(20+10*k)+' questions</small></button>').join('')+'</section>';
 v.querySelectorAll('button').forEach(b=>b.onclick=async()=>{try{track=+b.dataset.k;const d=await post('/start',{track});items=d.items;session=d.id;answers=[];i=0;show()}catch{error()}})
}
function show(){
 const q=items[i];
 v.innerHTML='<article><em>N'+(track+2)+' · QUESTION '+(i+1)+' / '+items.length+'</em><progress max="'+items.length+'" value="'+answers.filter(Boolean).length+'"></progress><h2></h2><section></section><nav><button id="back">'+(i?'Précédente':'Quitter')+'</button><button class="primary" id="next">'+(i===items.length-1?'Corriger la série':'Suivante →')+'</button></nav></article>';
 v.querySelector('h2').textContent=q.prompt;
 const next=v.querySelector('#next');next.disabled=!answers[i];
 for(const [k,val] of Object.entries(q.options)){
 const b=document.createElement('button');b.textContent=k+'  ·  '+val;b.className=answers[i]===k?'selected':'';b.setAttribute('aria-pressed',String(answers[i]===k));b.onclick=()=>{answers[i]=k;show()};v.querySelector('section').append(b)}
 v.querySelector('#back').onclick=()=>{if(i){i--;show()}else if(confirm('Quitter la série et perdre les réponses ?'))home()};
 next.onclick=async()=>{if(i<items.length-1){i++;show();return}next.disabled=true;
 try{const d=await post('/finish',{id:session,answers});v.innerHTML='<h1>'+d.score+' / '+items.length+'</h1><p>Résultat de la série N'+(track+2)+' · '+d.errors.length+' erreur(s)</p><button class="primary">Retour aux séries</button>';v.querySelector('button').onclick=home;
 for(const n of d.errors){const a=document.createElement('article');a.textContent=(n.i+1)+'. '+items[n.i].prompt+' — Ta réponse : '+items[n.i].options[answers[n.i]]+' · Réponse attendue : '+n.value;v.append(a)}}catch{error()}}
}
document.querySelector('#stop').onclick=async()=>{if(confirm('Arrêter le serveur local et terminer les séries en cours ?')){try{await post('/stop',{});v.textContent='Simulateur arrêté. Tu peux fermer cet onglet.'}catch{error()}}};home()
</script></html>"""
def load():
    raw=(BASE/'simulations.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=json.loads((BASE/'manifest.json').read_bytes())['simulations.json']:raise ValueError('Kit modifié')
    groups=[[],[],[]]
    for q in json.loads(raw):
        k=['L2','BANK','CYBER'].index(q['track'])
        opts=json.loads(q['options_json'])
        if q['is_active'] or not q['category'].startswith('SS97 DEMO calcul ') or set(opts)!=set('ABCD') or q['correct_option'] not in opts:raise ValueError('Exercice inattendu')
        groups[k].append((dict(prompt=q['prompt'],options=opts),q['correct_option']))
    if list(map(len,groups))!=[20,30,40]:raise ValueError('Kit incomplet')
    return groups
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,value,code=200):
        html=isinstance(value,str)
        b=(value if html else json.dumps(value)).encode()
        self.send_response(code)
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def allowed(self):return self.headers.get('Host') in [f'localhost:{PORT}',f'127.0.0.1:{PORT}']
    def do_GET(self):
        if not self.allowed():return self.send({},403)
        if self.path=='/':return self.send(HTML)
        if self.path=='/status':return self.send({'version':VERSION})
        self.send({},404)
    def do_POST(self):
        if not self.allowed() or self.headers.get('Origin')!='http://'+self.headers['Host'] or self.headers.get('X-SS97')!='atelier':return self.send({},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<2048:raise ValueError()
            d=json.loads(self.rfile.read(n))
            if self.path=='/stop':
                self.send({});self.server.shutdown();return
            with lock:
                if self.path=='/start' and type(d['track']) is int and 0<=d['track']<3:
                    rows=groups[d['track']].copy();random.SystemRandom().shuffle(rows)
                    sid=secrets.token_urlsafe(24)
                    if len(sessions)>=24:sessions.pop(next(iter(sessions)))
                    sessions[sid]=rows
                    reply=dict(items=[r[0] for r in rows],id=sid)
                elif self.path=='/finish':
                    rows=sessions[d['id']];a=d['answers']
                    if type(a)!=list or len(a)!=len(rows) or not all(x in ('A','B','C','D') for x in a):raise ValueError()
                    errors=[dict(i=i,value=q['options'][k]) for i,(q,k) in enumerate(rows) if k!=a[i]]
                    del sessions[d['id']]
                    reply=dict(score=len(rows)-len(errors),errors=errors)
                else:raise ValueError()
        except (ValueError,TypeError,KeyError):return self.send({},400)
        self.send(reply)
def running():
    c=http.client.HTTPConnection('127.0.0.1',PORT,timeout=1)
    try:
        c.request('GET','/status')
        return json.loads(c.getresponse().read(500))=={'version':VERSION}
    except (OSError,ValueError,http.client.HTTPException):return False
    finally:c.close()
if __name__=='__main__':
    os.umask(0o077)
    groups=load()
    if '--serve' in sys.argv:
        sessions={};lock=threading.Lock()
        with ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as server:server.serve_forever()
    else:
        if not running():
            with (BASE/'atelier.log').open('ab') as log:
                p=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--serve'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
            for _ in range(50):
                if running():break
                if p.poll() is not None:break
                time.sleep(.1)
        if not running():sys.exit('Serveur indisponible, vérifier le port 8098 et atelier.log')
        print('ATELIER PRÊT · 90 exercices ·',URL,'· aucune tentative officielle')
