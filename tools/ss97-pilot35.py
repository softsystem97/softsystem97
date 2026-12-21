"""Local SS97 pilot. Run with the Bench interpreter. No writes to hooks or database records."""
from pathlib import Path
import os,sys,hashlib,time,json,socket,subprocess,http.client,shutil
from urllib.parse import urlparse
HOME=Path.home()
BENCH=HOME/'frappe-bench'
SITES=BENCH/'sites'
SITE='ss97-test.localhost'
LOCAL='127.0.0.1'
DEMO='/ss97-auto35'
HTML=HOME/'ss97-auto35.html'
PRIVATE=SITES/SITE/'private'
LOG=PRIVATE/'auto35-pilot.log'
JS='(()=>{\n if(location.hostname!==\'ss97-test.localhost\'||location.pathname.replace(/\\/$/,\'\')!==\'/portail-client\')return;\n function attach(){\n const title=[...document.querySelectorAll(\'h1,h2,h3,h4\')].find(x=>x.textContent.trim().toLowerCase()===\'nos services\');\n const zone=document.querySelector(\'#services\')||title?.parentElement;\n if(document.getElementById(\'ss97-auto-link\'))return;\n const link=document.createElement(\'a\');link.id=\'ss97-auto-link\';link.href=\'/ss97-auto35\';link.textContent=\'Gestion automobile · Démo 35 véhicules →\';\n const style=document.createElement(\'style\');style.textContent=`\n #ss97-auto-link{display:block;position:relative;background:#106057;color:#fff;padding:16px 20px;margin:18px auto;border-radius:12px;font:600 17px/1.5 system-ui;max-width:1060px}\n [data-ss97-services]{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(min(100%,275px),1fr))!important;gap:20px!important;height:auto!important;grid-auto-rows:auto!important;grid-template-rows:none!important}\n [data-ss97-services]>:is(.ss-carte,.service-card,.ss-service-card){position:relative!important;inset:auto!important;transform:none!important;grid-area:auto!important;height:auto!important;min-height:155px!important;margin:0!important;overflow-wrap:anywhere}\n [data-ss97-services]>:is(.ss-carte,.service-card,.ss-service-card) :is(h2,h3,h4,p){position:static!important;height:auto!important;line-height:1.45!important;white-space:normal!important;margin:6px 0!important}\n `;document.head.append(style);\n for(const c of (zone||document).querySelectorAll(\'.ss-carte,.service-card,.ss-service-card\')){\n const g=c.parentElement;if(g.children.length>=2&&[...g.children].every(x=>x.matches(\'.ss-carte,.service-card,.ss-service-card\')))g.dataset.ss97Services=\'1\'\n }\n const grid=zone?.querySelector(\'[data-ss97-services]\');if(grid)grid.before(link);else if(title)title.after(link);else if(zone)zone.before(link);else (document.querySelector("main")||document.body).prepend(link)\n }\n if(document.readyState===\'loading\')document.addEventListener(\'DOMContentLoaded\',attach);else attach();\n window.addEventListener(\'load\',attach);setTimeout(attach,2500)\n})();\n'
def check_html():
    data=HTML.read_bytes()
    if hashlib.sha256(data).hexdigest()!='9a9156e0da5c3ce5145af0609b96e5b0504a2e8122467c0dfd07571174732db9':
        raise SystemExit('Démo locale absente ou différente, arrêt.')
    return data

def middleware(app,html):
    def pilot(env,start):
        port=env.get('SERVER_PORT')
        if env.get('HTTP_HOST') not in (SITE,SITE+':'+port) or env.get('REMOTE_ADDR')!=LOCAL:
            start('403 Forbidden',[]);return [b'Local only']
        for k in list(env):
            if k.startswith('HTTP_X_FORWARDED_') or k in ('HTTP_X_FRAPPE_SITE_NAME','HTTP_FORWARDED'):
                env.pop(k)
        env['HTTP_X_FRAPPE_SITE_NAME']=SITE
        path=env.get('PATH_INFO','').rstrip('/')
        if path in (DEMO,DEMO+'.js'):
            body,mime=(html,'text/html') if path==DEMO else (JS.encode(),'application/javascript')
            start('200 OK',[('Content-Type',mime+'; charset=utf-8'),('Cache-Control','no-store'),('X-SS97-Pilot','35')])
            return [body] if env.get('REQUEST_METHOD')=='GET' else []
        if path!='/portail-client' or env.get('REQUEST_METHOD')!='GET':
            return app(env,start)
        env['HTTP_ACCEPT_ENCODING']='identity'
        env.pop('HTTP_IF_NONE_MATCH',None);env.pop('HTTP_IF_MODIFIED_SINCE',None)
        meta=[];chunks=[]
        def hold(status,headers,exc_info=None):
            meta[:]=[status,headers]
            return chunks.append
        resp=app(env,hold)
        try:chunks.extend(resp)
        finally:
            if hasattr(resp,'close'):resp.close()
        status,headers=meta
        body=b''.join(chunks)
        h={k.lower():v for k,v in headers}
        pos=body.lower().rfind(b'</body>')
        if status.startswith('200 ') and 'text/html' in h.get('content-type','') and not h.get('content-encoding') and pos>=0:
            body=body[:pos]+b'<script src="/ss97-auto35.js"></script>'+body[pos:]
            headers=[(k,v) for k,v in headers if k.lower() not in ('content-length','etag','cache-control','last-modified','content-md5')]
            headers.extend([('Content-Length',str(len(body))),('Cache-Control','private, no-store')])
        start(status,headers)
        return [body]
    return pilot

def serve(port):
    import frappe.app
    from werkzeug.middleware.shared_data import SharedDataMiddleware
    from werkzeug.serving import run_simple
    frappe.app._site=SITE
    app=SharedDataMiddleware(frappe.app.application,{'/assets':str(SITES/'assets')},cache=False)
    run_simple(LOCAL,port,middleware(app,check_html()),threaded=True,use_debugger=False,use_reloader=False)

def listening(port):
    try:
        with socket.create_connection((LOCAL,port),.5):return True
    except OSError:return False

def probe(port,path):
    c=http.client.HTTPConnection(LOCAL,port,timeout=8)
    try:
        c.request('GET',path,headers={'Host':f'{SITE}:{port}'})
        r=c.getresponse()
        return r.status,r.getheader('X-SS97-Pilot'),r.read(3000000)
    except (OSError,http.client.HTTPException):return 0,None,b''
    finally:c.close()

def spawn(args,log):
    return subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=log,cwd=BENCH,start_new_session=True)

def ready(p,port):
    for _ in range(80):
        if p.poll() is not None:break
        if listening(port):return
        time.sleep(.2)
    raise SystemExit(f'Démarrage à vérifier sur {port} ; journal privé : {LOG}')

def run():
    check_html()
    cfg={}
    for path in (SITES/'common_site_config.json',SITES/SITE/'site_config.json'):
        if path.exists():cfg.update(json.loads(path.read_text()))
    import redis
    with LOG.open('ab') as log:
        for name,default in [('redis_cache',13000),('redis_queue',11000)]:
            url=cfg.get(name) or f'redis://127.0.0.1:{default}'
            u=urlparse(url)
            if u.hostname not in ('127.0.0.1','localhost') or u.port!=default or u.scheme!='redis':
                sys.exit(name+' : configuration personnalisée, arrêt sans changement.')
            if not listening(default):
                conf=BENCH/'config'/(name+'.conf')
                if not conf.is_file() or not shutil.which('redis-server'):sys.exit(name+' : fichier de configuration ou redis-server absent.')
                p=spawn(['redis-server',str(conf),'--bind',LOCAL,'--protected-mode','yes','--daemonize','no'],log)
                ready(p,default)
                print(name,'PID',p.pid)
            try:
                if not redis.Redis.from_url(url,socket_timeout=3).ping():sys.exit('Redis ne répond pas')
            except Exception as e:sys.exit(name+' : '+type(e).__name__)
            print(name,default,'PONG')
        for port in (8000,8035):
            if not listening(port):
                p=spawn([sys.executable,str(Path(__file__).resolve()),'serve',str(port)],log)
                ready(p,port)
                print('Pilote local PID',p.pid)
            if probe(port,DEMO)[1]=='35':break
        else:sys.exit('Ports occupés, aucun service arrêté.')
        base=f'http://{SITE}:{port}'
        print('Démo vérifiée',base+DEMO)
        for route in ('/api/method/ping','/portail-client'):
            code,_,data=probe(port,route)
            print(base+route,'HTTP',code,'script inclus' if b'/ss97-auto35.js' in data else '')
        print('Journal privé',LOG)
if __name__=='__main__':
    os.chdir(SITES)
    if not (SITES/SITE/'site_config.json').is_file():sys.exit('Site de test absent')
    if sys.argv[1:]:serve(int(sys.argv[2]))
    else:run()
