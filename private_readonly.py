"""Private account viewer. Only three whitelisted GET routes, no trading API."""
import hashlib,hmac,json,time,urllib.parse,urllib.request,urllib.error,threading

PATHS={'spot':{'/api/v3/openOrders'},'futures':{'/api/v1/private/order/list/open_orders','/api/v1/private/position/open_positions'}}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

ERRORS={401:'Autenticación rechazada; clave, firma o acceso API no aceptado',402:'Clave API caducada',406:'IP de salida no incluida en la lista permitida',511:'Cuenta o clave sin acceso a esta ruta',602:'Firma rechazada; compruebe que API Key y Secret corresponden',701:'Falta permiso de lectura',703:'Falta permiso de lectura de información de operaciones',1000:'Cuenta de futuros inexistente o no activada',700003:'Marca de tiempo fuera de la ventana permitida',700002:'Firma spot rechazada'}
def safe_error(data,http=None):
    # Only allow a short integer provider code out; never relay arbitrary server
    # text, headers or request URLs, which can echo credentials/signatures.
    value=data.get('code') if isinstance(data,dict) else None
    code=int(str(value)) if str(value).lstrip('-').isdigit() and len(str(value))<=8 else None
    prefix=f'MEXC HTTP {http}' if http else 'MEXC rechazó la consulta'
    if code is not None:prefix+=f' · código {code}'
    return prefix+' · '+ERRORS.get(code,'Causa no identificada; compruebe acceso API y configuración. No amplíe permisos de trading.')

def server_time():
    # Sign with exchange time; do not change Windows clock. No private headers.
    started=time.monotonic()
    try:
        with urllib.request.build_opener(NoRedirect).open('https://api.mexc.com/api/v3/time',timeout=5) as r:value=json.load(r)['serverTime']
        if not isinstance(value,(int,float)) or value<=0 or time.monotonic()-started>5:raise ValueError()
        return value/1000
    except Exception:raise ValueError('No se pudo obtener la hora pública de MEXC; consulta privada no enviada') from None

def signed_request(market,path,key,secret,params=None,now=None):
    if path not in PATHS.get(market,set()):raise ValueError('Ruta privada no permitida')
    params=dict(params or {});stamp=str(int((time.time() if now is None else now)*1000))
    if market=='spot':
        params.update(timestamp=stamp,recvWindow=5000)
        query=urllib.parse.urlencode(params)
        signature=hmac.new(secret.encode(),query.encode(),hashlib.sha256).hexdigest()
        headers={'X-MEXC-APIKEY':key};query+='&signature='+signature
    else:
        query=urllib.parse.urlencode(sorted(params.items()))
        signature=hmac.new(secret.encode(),(key+stamp+query).encode(),hashlib.sha256).hexdigest()
        headers={'ApiKey':key,'Request-Time':stamp,'Signature':signature,'Recv-Window':'10','Content-Type':'application/json'}
    return urllib.request.Request('https://api.mexc.com'+path+('?' + query if query else ''),headers=headers,method='GET')

def read(market,path,key,secret,params=None):
    if path not in PATHS.get(market,set()):raise ValueError('Ruta privada no permitida')
    req=signed_request(market,path,key,secret,params,now=server_time())
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=12) as r:data=json.load(r)
    except urllib.error.HTTPError as e:
        code=e.code
        try:data=json.loads(e.read(16384))
        except Exception:data=None
        finally:e.close()
        raise ValueError(safe_error(data,code)) from None
    except Exception:raise ValueError('No se pudo consultar MEXC; revise conexión y reloj del equipo') from None
    if isinstance(data,dict) and (data.get('success') is False or data.get('code',0) not in (0,200)):
        # Never echo request URLs, keys, signatures or provider messages.
        raise ValueError(safe_error(data))
    return data.get('data',data) if isinstance(data,dict) else data

class AccountReader:
    def __init__(self):self.lock=threading.Lock();self.credentials={};self.cache={};self.expires=0
    def configure(self,data):
        market=data.get('market');key=data.get('key','').strip();secret=data.get('secret','').strip()
        if market not in PATHS:raise ValueError('Mercado inválido')
        if not key or not secret or len(key)>256 or len(secret)>256:raise ValueError('API Key y Secret requeridos')
        with self.lock:self.credentials[market]=(key,secret);self.cache={};self.expires=time.time()+8*3600
        return {'ok':True}
    def disconnect(self):
        with self.lock:self.credentials.clear();self.cache={};self.expires=0
        return {'ok':True}
    def snapshot(self):
        with self.lock:
            if self.expires and time.time()>self.expires:self.credentials.clear();self.cache={}
            if not self.credentials:return {'configured':False,'markets':{},'note':'Configure claves de solo lectura. No se consultó su cuenta.'}
            if self.cache and time.time()-self.cache['received']<20:return self.cache
            result={'configured':True,'received':time.time(),'markets':{},'note':'CUENTA REAL · SOLO LECTURA. No incluye órdenes condicionales, TP/SL ni trailing; no es el historial de ejecuciones.'}
            for market,(key,secret) in self.credentials.items():
                try:
                    if market=='spot':
                        orders=read(market,'/api/v3/openOrders',key,secret)
                        if not isinstance(orders,list):raise ValueError('Formato spot inesperado')
                        result['markets'][market]={'orders':orders,'note':'Órdenes spot abiertas; no son posiciones long/short ni saldos. Si el proveedor limita resultados, consulte también MEXC.'}
                    else:
                        orders=[]
                        for page in range(1,21):
                            batch=read(market,'/api/v1/private/order/list/open_orders',key,secret,{'page_num':page,'page_size':100})
                            if not isinstance(batch,list):raise ValueError('Formato de órdenes inesperado')
                            orders.extend(batch)
                            if len(batch)<100:break
                        else:raise ValueError('Más de 2.000 órdenes: listado no completo; consulte MEXC')
                        positions=read(market,'/api/v1/private/position/open_positions',key,secret)
                        if not isinstance(positions,list):raise ValueError('Formato de posiciones inesperado')
                        result['markets'][market]={'orders':orders,'positions':positions}
                except ValueError as e:result['markets'][market]={'error':str(e)}
            self.cache=result;return result
