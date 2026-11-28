"""Loopback-only authenticated dashboard. Run: python app.py --open"""
import argparse,json,secrets,threading,time,webbrowser,urllib.parse,hashlib,zipfile,io,sqlite3
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path
from engine import Engine,ROOT
from private_readonly import AccountReader
import reporting
import assistant_local

def exclusive_lock(path):
    path=Path(str(path)+'.lock');path.parent.mkdir(parents=True,exist_ok=True);handle=open(path,'a+b')
    handle.seek(0);handle.write(b'0');handle.flush();handle.seek(0)
    try:
        import os
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        handle.close();raise SystemExit('Ya hay un proceso usando esta base de datos. Cierre el lanzador anterior.')
    return handle

def make_server(engine,port=8765,password=None):
    password=password or secrets.token_urlsafe(18)
    sessions={};failures=[];origin=f'http://127.0.0.1:{port}'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass # Never log session/password or request body.
        def send(self,code,body,kind='application/json',headers=None):
            if not isinstance(body,bytes):body=(json.dumps(body,ensure_ascii=False) if kind=='application/json' else body).encode()
            self.send_response(code)
            for k,v in {'Content-Type':kind+'; charset=utf-8','Content-Length':str(len(body)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",**(headers or {})}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def session(self):
            try:
                c=SimpleCookie(self.headers.get('Cookie',''));sid=c['lab'].value
                data=sessions.get(sid)
                return data if data and data['expires']>time.time() else None
            except (KeyError,ValueError):return None
        def host_ok(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
        def do_GET(self):
            if not self.host_ok():return self.send(403,{'error':'Host no permitido'})
            path=urllib.parse.urlsplit(self.path).path
            if path in ('/','/app.js','/signal-view.js','/chat.js','/help.js','/style.css'):
                file=ROOT/'static'/({'/':'index.html'}.get(path,path[1:]));mime={'/':'text/html','/app.js':'text/javascript','/signal-view.js':'text/javascript','/chat.js':'text/javascript','/help.js':'text/javascript','/style.css':'text/css'}[path]
                return self.send(200,file.read_bytes(),mime)
            session=self.session()
            if not session:return self.send(401,{'error':'Inicie sesión con la clave del lanzador'})
            if path=='/api/real-account':return self.send(200,session['reader'].snapshot())
            if path in ('/api/trades','/api/trades.csv'):
                try:
                    params={k:v[-1] for k,v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
                    with engine.lock:result=reporting.report(engine.db,params)
                    if path.endswith('.csv'):return self.send(200,reporting.csv_bytes(result),'text/csv',{'Content-Disposition':'attachment; filename=operaciones-simuladas.csv'})
                    total=len(result['rows']);result['rows']=result['rows'][-500:][::-1];result['total']=total
                    return self.send(200,result)
                except (ValueError,OverflowError):return self.send(400,{'error':'Filtros inválidos'})
            if path=='/api/state':return self.send(200,dict(engine.snapshot(),csrf=session['csrf']))
            if path=='/api/backup':
                # SQLite online backup gives a consistent state including WAL.
                target=engine.path.parent/'backup.sqlite'
                with engine.lock:
                    dst=sqlite3.connect(target);engine.db.backup(dst);dst.close()
                buf=io.BytesIO()
                with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
                    z.write(target,'data/lab.sqlite')
                    for p in ROOT.rglob('*'):
                        if p.is_file() and not any(part.startswith('.') for part in p.relative_to(ROOT).parts) and 'data' not in p.relative_to(ROOT).parts and '__pycache__' not in p.parts and p.suffix not in ('.zip','.lock'):z.write(p,p.relative_to(ROOT))
                    for name in ('models','research'):
                        for p in (engine.path.parent/name).rglob('*'):
                            if p.is_file():z.write(p,'data/'+name+'/'+str(p.relative_to(engine.path.parent/name)))
                return self.send(200,buf.getvalue(),'application/zip',{'Content-Disposition':'attachment; filename=cripto-lab-respaldo.zip'})
            return self.send(404,{'error':'No encontrado'})
        def do_POST(self):
            if not self.host_ok() or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}':return self.send(403,{'error':'Origen no permitido'})
            try:
                length=int(self.headers.get('Content-Length',0))
                if length<1 or length>16384:raise ValueError('Tamaño de solicitud inválido')
                if not self.headers.get('Content-Type','').startswith('application/json'):raise ValueError('Se requiere JSON')
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise ValueError('Objeto requerido')
                if self.path=='/api/login':
                    now=time.time();failures[:]=[t for t in failures if now-t<60]
                    if len(failures)>=10:return self.send(429,{'error':'Espere un minuto'})
                    if not secrets.compare_digest(str(data.get('password','')),password):failures.append(now);return self.send(401,{'error':'Clave incorrecta'})
                    # Purge expired sessions and any in-memory private credentials.
                    for expired in [s for s,v in sessions.items() if v['expires']<=now]:sessions.pop(expired)
                    sid=secrets.token_urlsafe(32);sessions[sid]={'csrf':secrets.token_urlsafe(32),'expires':now+8*3600,'reader':AccountReader()}
                    return self.send(200,{'ok':True},headers={'Set-Cookie':f'lab={sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'})
                session=self.session()
                if not session:return self.send(401,{'error':'Sesión requerida'})
                if not secrets.compare_digest(self.headers.get('X-CSRF',''),session['csrf']):return self.send(403,{'error':'Token CSRF inválido'})
                if self.path=='/api/real-connect':result=session['reader'].configure(data)
                elif self.path=='/api/real-disconnect':result=session['reader'].disconnect()
                elif self.path=='/api/chat':result=assistant_local.answer(data.get('question'),engine,data.get('market','spot:BTC'))
                elif self.path=='/api/command':result=engine.command(data['action'],data.get('data'))
                elif self.path=='/api/job':result=engine.launch_job(data['kind'],data['market'],data['base'],data.get('architecture','classic'))
                else:return self.send(404,{'error':'No encontrado'})
                self.send(200,result)
            except (ValueError,KeyError,TypeError) as e:self.send(400,{'error':str(e)})
            except Exception:self.send(500,{'error':'Error interno. Revise el proceso local.'})
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler);server.daemon_threads=True
    return server,password

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--open',action='store_true');p.add_argument('--port',type=int,default=8765);p.add_argument('--data',type=Path);args=p.parse_args()
    process_lock=exclusive_lock(args.data or ROOT/'data'/'lab.sqlite')
    engine=Engine(args.data);server,password=make_server(engine,args.port,password=(ROOT/'.local-password').read_text(encoding='utf-8').strip() if (ROOT/'.local-password').exists() else None)
    print(f'\nCRIPTO LAB — SIMULACIÓN LOCAL\nhttp://127.0.0.1:{args.port}\nClave de sesión: {password}\nNo comparta esta clave. Ctrl+C para salir.\n',flush=True)
    threading.Thread(target=engine.run,daemon=True).start()
    if args.open:webbrowser.open(f'http://127.0.0.1:{args.port}')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:engine.shutdown.set();server.server_close();process_lock.close()
