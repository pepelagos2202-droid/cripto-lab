import sqlite3,json,time,threading,math,hashlib,datetime,uuid
from pathlib import Path
import market as mx
import research

ROOT=Path(__file__).parent
DEFAULT=json.loads((ROOT/'config.example.json').read_text())
def key(m,b):return m+':'+b

class Engine:
    def __init__(self,path=None):
        self.path=Path(path or ROOT/'data'/'lab.sqlite');self.path.parent.mkdir(parents=True,exist_ok=True)
        self.candle_windows={}
        self.lock=threading.RLock();self.job_lock=threading.Lock();self.shutdown=threading.Event()
        self.db=sqlite3.connect(self.path,check_same_thread=False);self.db.row_factory=sqlite3.Row
        self.db.executescript('''PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS candles(m TEXT,b TEXT,t INTEGER,received REAL,source TEXT,payload TEXT,PRIMARY KEY(m,b,t));
        CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY,m TEXT,b TEXT,received REAL,payload TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,t REAL,kind TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY,m TEXT,b TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,t REAL,status TEXT,payload TEXT);
        ''')
        self.s=self.load('state') or dict(config=DEFAULT.copy(),capital_initialized=False,collecting=False,entries=False,managing=False,manual_override=False,accounts={'spot':600.,'futures':400.},positions=[],realized=0.,fees=0.,initial=1000.,quotes={},specs={},errors={},last_signal={},active={},policy={},reserve={},day='',day_equity=1000.)
        self.s['config'].setdefault('long_threshold',.6)
        self.s['config'].setdefault('short_threshold',.4)
        self.s.setdefault('analysis',{})
        self.s.setdefault('last_prediction',{})
        # Interrupted jobs cannot silently appear to keep running.
        self.db.execute("UPDATE jobs SET status='interrumpido' WHERE status='ejecutando'");self.save();self.db.commit()
    def load(self,k):
        r=self.db.execute('SELECT v FROM kv WHERE k=?',(k,)).fetchone();return json.loads(r[0]) if r else None
    def save(self):self.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('state',json.dumps(self.s,allow_nan=False)))
    def event(self,kind,**data):self.db.execute('INSERT INTO events(t,kind,payload) VALUES (?,?,?)',(time.time(),kind,json.dumps(data,allow_nan=False)))
    def rows(self,m,b):return [json.loads(r[0]) for r in self.db.execute('SELECT payload FROM candles WHERE m=? AND b=? ORDER BY t',(m,b))]
    def ingest(self,m,b,rows,source):
        with self.lock,self.db:
            n=0
            for r in rows:
                label=source
                if source=='observation' and time.time()-r['t']>120:label='historical_catchup'
                n+=self.db.execute('INSERT OR IGNORE INTO candles VALUES (?,?,?,?,?,?)',(m,b,r['t'],time.time(),label,json.dumps(r))).rowcount
            return n
    def model(self,id):
        r=self.db.execute('SELECT payload FROM models WHERE id=?',(id,)).fetchone()
        if not r:raise ValueError('Modelo inexistente')
        return json.loads(r[0])
    def equity(self):
        return sum(self.s['accounts'].values())+sum(p['margin']+self.unrealized(p) for p in self.s['positions'])
    def unrealized(self,p):
        q=self.s['quotes'].get(p['key']);direction=p.get('direction',1)
        return ((q['bid' if direction==1 else 'ask'] if q else p['price'])-p['price'])*p['units']*direction
    def accounting_error(self):
        balance=sum(self.s['accounts'].values())+sum(p['margin'] for p in self.s['positions'])
        # realized includes both fees for closed positions, open entry fees separately.
        expected=self.s['initial']+self.s['realized']-sum(p['fee'] for p in self.s['positions'])
        return not math.isfinite(balance) or abs(balance-expected)>1e-6 or any(v<-.000001 for v in self.s['accounts'].values())
    def guard(self,k,now=None):
        now=now or time.time();q=self.s['quotes'].get(k);spec=self.s['specs'].get(k)
        if self.accounting_error():return 'Estado contable incoherente'
        if self.s['errors']:return 'Errores sin resolver: '+', '.join(self.s['errors'])
        if not q or now-q['received']>self.s['config']['stale_seconds']:return 'Cotización ausente o caducada'
        if q['market_time'] and (now-q['market_time']>self.s['config']['stale_seconds'] or q['market_time']>now+10):return 'Fecha del mercado caducada o futura'
        if not spec or now-spec['received']>86400:return 'Especificaciones ausentes o caducadas'
        return None
    def configure(self,c):
        cfg=self.s['config'].copy()
        limits={'long_threshold':(.01,.99),'short_threshold':(.01,.99),'capital':(10,1e8),'spot_pct':(0,100),'budget':(1,1e6),'leverage':(1,5),'max_positions':(1,50),'max_exposure':(1,1e8),'risk_pct':(.01,10),'daily_loss':(0,1e8),'stop_pct':(.05,20),'target_pct':(.05,50),'max_minutes':(1,240),'slippage_bps':(0,500),'history_spread_bps':(0,500),'stale_seconds':(10,300),'poll_seconds':(10,60)}
        for k,v in c.items():
            if k in limits:
                if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not limits[k][0]<=v<=limits[k][1]:raise ValueError('Valor inválido: '+k)
                if k in ('max_positions','poll_seconds','max_minutes') and int(v)!=v:raise ValueError('Se requiere entero: '+k)
                cfg[k]=v
            elif k=='auto_start':
                if not isinstance(v,bool):raise ValueError('auto_start debe ser booleano')
                cfg[k]=v
            elif k in ('symbols','markets'):
                allowed=['BTC','ETH'] if k=='symbols' else ['spot','futures']
                if not isinstance(v,list) or not v or len(v)!=len(set(v)) or any(x not in allowed for x in v):raise ValueError('Selección inválida')
                cfg[k]=v
            else:raise ValueError('Configuración desconocida: '+k)
        if cfg['short_threshold']>=cfg['long_threshold']:raise ValueError('El umbral short debe ser menor que el umbral long')
        if self.s['capital_initialized'] and (cfg['capital']!=self.s['initial'] or cfg['spot_pct']!=self.s['config']['spot_pct']):raise ValueError('Capital/asignación bloqueados después de la primera operación; cree otra carpeta de datos para otro experimento')
        if any(p['market'] not in cfg['markets'] or p['base'] not in cfg['symbols'] for p in self.s['positions']):raise ValueError('No quite fuentes con posiciones abiertas')
        if not self.s['capital_initialized']:
            self.s['initial']=cfg['capital'];self.s['accounts']={'spot':cfg['capital']*cfg['spot_pct']/100,'futures':cfg['capital']*(1-cfg['spot_pct']/100)};self.s['day_equity']=cfg['capital']
        self.s['config']=cfg
        self.s['errors']={k:v for k,v in self.s['errors'].items() if ':' not in k or (k.split(':')[0] in cfg['markets'] and k.split(':')[1] in cfg['symbols'])}
    def command(self,action,data=None):
        data=data or {}
        with self.lock,self.db:
            if action=='config':self.configure(data)
            elif action=='collect':self.s['collecting']=True
            elif action=='collect_stop':self.s['collecting']=False
            elif action=='start':self.s.update(entries=True,managing=True,manual_override=False)
            elif action=='pause':self.s.update(entries=False,manual_override=True)
            elif action=='stop':self.s.update(entries=False,managing=False,manual_override=True)
            elif action=='close':
                targets=[p for p in self.s['positions'] if data.get('id') in (None,p['id'])]
                for p in targets:
                    q=self.s['quotes'].get(p['key'])
                    if not q or time.time()-q['received']>self.s['config']['stale_seconds']:raise ValueError('Se requiere cotización reciente para cerrar')
                for p in targets:self.close(p,'cierre manual explícito')
            elif action=='policy':
                k=data['key'];m,b=k.split(':')
                if m not in ('spot','futures') or b not in ('BTC','ETH'):raise ValueError('Mercado inválido')
                if data['policy'] not in ('rules','neural'):raise ValueError('Política inválida')
                if data['policy']=='neural':
                    model=self.model(data['model'])
                    if (model['market'],model['base'])!=(m,b):raise ValueError('Modelo incompatible')
                    self.s['active'][k]=data['model']
                self.s['policy'][k]=data['policy']
            else:raise ValueError('Acción desconocida')
            self.event('control',action=action,data=data);self.save()
        return {'ok':True}
    def close(self,p,reason):
        q=self.s['quotes'][p['key']];cfg=self.s['config']
        direction=p.get('direction',1);side='sell' if direction==1 else 'buy'
        px=mx.rounded(q['bid' if direction==1 else 'ask']*(1-direction*cfg['slippage_bps']/10000),p['tick'],direction==-1)
        gross=(px-p['price'])*p['units']*direction;fee=px*p['units']*p['fee_rate'];net=gross-fee-p['fee']
        self.s['accounts'][p['market']]+=p['margin']+gross-fee;self.s['realized']+=net;self.s['fees']+=fee;self.s['positions'].remove(p)
        self.event('order',id=p['id']+'-close',side=side,direction=direction,effect='close',position=p['id'],reason=reason,simulation=True)
        self.event('fill',id=p['id']+'-close',side=side,direction=direction,effect='close',price=px,qty=p['qty'],net=net,gross=gross,fee=fee,price_move_pct=(px/p['price']-1)*100,margin_return_pct=net/p['margin']*100,reason=reason,position=p,simulation=True)
        self.event('decision',key=p['key'],action='SELL' if direction==1 else 'COVER',accepted=True,reason=reason,policy=p['policy'],model=p['model'],position=p['id'],simulation=True)
    def process(self,m,b,now=None):
        now=now or time.time();k=key(m,b);cfg=self.s['config'];q=self.s['quotes'][k]
        rows=self.rows(m,b);x=research.features(rows[-21:]);activation=None;prob=None
        latest=rows[-1]['t'] if rows else 0
        data_reason='Se requieren 21 velas cerradas consecutivas (sin huecos)' if x is None else 'Velas caducadas o futuras' if not 0<=now-(latest+60)<=60 else None
        signal=research.rule(x) if x is not None and not data_reason else None
        model_id=None;policy=self.s['policy'].get(k,'rules')
        if policy=='neural':
            model_id=self.s['active'].get(k)
            if not model_id:signal=None;data_reason=data_reason or 'Modelo neuronal no preparado'
            elif x is not None and not data_reason:
                prob,activation=research.forward(self.model(model_id),x);signal=research.neural_signal(prob,cfg,m)
        calibration_note='calibración sigmoide experimental' if activation and activation.get('calibrated_probability') is not None else 'sin calibración'
        explanation=data_reason or (f"Salida neuronal {prob:.4f}; long >= {cfg['long_threshold']:.4f}"+(f"; short <= {cfg['short_threshold']:.4f}" if m=='futures' else '')+f" ({calibration_note})" if policy=='neural' else f'Reglas long: retorno 5m={x[1]:.6f}; 20m={x[2]:.6f}')
        held=next((p for p in self.s['positions'] if p['key']==k),None)
        signal_action='UNAVAILABLE' if signal is None else ('BUY' if signal==1 else 'SHORT' if signal==-1 else 'WAIT') if not held else 'HOLD'
        def exit_for(position):
            direction=position.get('direction',1)
            move=(q['bid' if direction==1 else 'ask']/position['price']-1)*100*direction
            return 'stop / hueco observado' if move<=-position['stop_pct'] else 'objetivo' if move>=position['target_pct'] else 'tiempo' if now-position['opened']>=position['max_minutes']*60 else 'cambio de señal' if signal is not None and signal!=direction else None
        exit_reason=exit_for(held) if held else None
        if exit_reason:
            signal_action='SELL' if held.get('direction',1)==1 else 'COVER';explanation=exit_reason+' · '+explanation
        self.s['analysis'][k]=dict(key=k,policy=policy,model=model_id,bar=latest,market_time=latest+60 if latest else None,evaluated_at=now,features=x,signal=signal,signal_action=signal_action,probability=prob,threshold=cfg['long_threshold'] if policy=='neural' else None,short_threshold=cfg['short_threshold'] if policy=='neural' and m=='futures' else None,explanation=explanation,data_reason=data_reason,quote_received=q['received'])
        # Model changes refresh predictions immediately, without resetting the
        # durable per-bar order gate. Never reuse another version's activations.
        prediction_key=[latest,policy,model_id,data_reason,cfg['long_threshold'],cfg['short_threshold']]
        if self.s['last_prediction'].get(k)!=prediction_key:
            self.s['last_prediction'][k]=prediction_key
            self.event('prediction' if policy=='neural' else 'signal',key=k,market_time=latest+60 if latest else None,received=now,policy=policy,model=model_id,features=x,signal=signal,signal_action=signal_action,explanation=explanation,probability=prob,activations=activation,source='observación actual; variables pueden usar histórico')
        good_quote=0<=now-q['received']<=cfg['stale_seconds'] and (not q['market_time'] or -10<=now-q['market_time']<=cfg['stale_seconds'])
        if self.s['managing'] and good_quote:
            for p in self.s['positions'][:]:
                if p['key']!=k:continue
                reason=exit_for(p)
                if reason:self.close(p,reason)
        if latest==self.s['last_signal'].get(k):return
        # One durable decision per finalized bar, including discarded entries.
        self.s['last_signal'][k]=latest
        reason=self.guard(k,now)
        if not reason and data_reason:reason=data_reason
        if not reason and not self.s['entries']:reason='Nuevas entradas pausadas'
        if not reason and held and exit_reason:reason='Posición cerrada; esperar otra vela antes de reabrir'
        if not reason and signal not in (-1,1):reason='Esperar: '+explanation
        if not reason and len(self.s['positions'])>=cfg['max_positions']:reason='Límite de posiciones'
        if not reason and any(p['key']==k for p in self.s['positions']):reason='Ya hay posición en este mercado/par'
        day=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).date().isoformat()
        if self.s['day']!=day:self.s['day']=day;self.s['day_equity']=self.equity()
        if not reason and cfg['daily_loss'] and self.s['day_equity']-self.equity()>=cfg['daily_loss']:reason='Límite de pérdida diaria (UTC)'
        p=None
        if not reason:
            try:
                p=mx.size_order(cfg,self.s['specs'][k],q['ask' if signal==1 else 'bid'],self.equity(),m,direction=signal)
                if p['margin']+p['fee']>self.s['accounts'][m]:raise ValueError('Saldo asignado insuficiente')
                if p['nominal']+sum(a['nominal'] for a in self.s['positions'])>cfg['max_exposure']:raise ValueError('Límite de exposición nominal')
            except ValueError as e:reason=str(e)
        self.event('decision',key=k,bar=latest,action=('BUY' if signal==1 else 'SHORT') if reason is None else 'WAIT',signal_action=signal_action,accepted=reason is None,reason=reason or 'Entrada autorizada por política y riesgo',policy=policy,model=model_id)
        if reason:return
        p.update(id=hashlib.sha256((k+str(latest)).encode()).hexdigest()[:20],key=k,market=m,base=b,opened=now,bar=latest,policy=policy,model=model_id,stop_pct=cfg['stop_pct'],target_pct=cfg['target_pct'],max_minutes=cfg['max_minutes'])
        self.s['accounts'][m]-=p['margin']+p['fee'];self.s['fees']+=p['fee'];self.s['positions'].append(p);self.s['capital_initialized']=True
        self.event('order',id=p['id'],side='buy' if signal==1 else 'sell',direction=signal,effect='open',simulation=True,position=p)
        self.event('fill',id=p['id'],side='buy' if signal==1 else 'sell',direction=signal,effect='open',price=p['price'],qty=p['qty'],fee=p['fee'],simulation=True)
    def cycle(self):
        with self.lock:cfg=self.s['config'].copy()
        future_batch=None;future_error=None
        for m in cfg['markets']:
            for b in cfg['symbols']:
                k=key(m,b)
                with self.lock:
                    if not self.s['collecting']:return
                    old=self.s['quotes'].get(k);sp=self.s['specs'].get(k)
                try:
                    if not sp or time.time()-sp['received']>3600:sp=mx.specs(m,b)
                    end=int(time.time()//60)*60
                    if self.candle_windows.get(k)!=end:
                        rows=mx.candles(m,b,end-1800,end)
                        self.ingest(m,b,rows,'observation' if old else 'historical_bootstrap')
                        if rows and max(r['t'] for r in rows)>=end-60:self.candle_windows[k]=end
                    if m=='futures':
                        if future_error is not None:raise future_error
                        if future_batch is None:
                            try:future_batch=mx.futures_quotes(cfg['symbols'])
                            except Exception as error:future_error=error;raise
                        if b not in future_batch:raise ValueError('Cotización ausente en respuesta agrupada')
                        q=future_batch[b]
                    else:q=mx.quote(m,b)
                    with self.lock,self.db:
                        before=json.loads(json.dumps(self.s))
                        self.s['specs'][k]=sp;self.s['quotes'][k]=q;self.s['errors'].pop(k,None)
                        self.db.execute('INSERT INTO quotes(m,b,received,payload) VALUES (?,?,?,?)',(m,b,q['received'],json.dumps(q)))
                        if old and q['received']-old['received']>cfg['stale_seconds']:self.event('gap',key=k,seconds=q['received']-old['received'],note='No se reconstruyen ejecuciones; gestión al primer precio observado')
                        if self.s['collecting'] and cfg['auto_start'] and not self.s['manual_override']:self.s.update(entries=True,managing=True)
                        try:
                            if self.s['collecting']:self.process(m,b)
                            self.save()
                        except Exception:
                            self.s=before
                            raise
                except Exception as e:
                    with self.lock,self.db:
                        msg=type(e).__name__+': '+str(e)[:300]
                        if self.s['errors'].get(k)!=msg:self.event('error',key=k,message=msg)
                        self.s['errors'][k]=msg;self.save()
    def run(self):
        while not self.shutdown.is_set():
            with self.lock:active=self.s['collecting'];delay=self.s['config']['poll_seconds']
            if active:self.cycle()
            self.shutdown.wait(delay if active else 1)
    def launch_job(self,kind,m,b,architecture='classic'):
        if architecture not in ('classic','deep'):raise ValueError('Arquitectura no válida')
        if kind not in ('history','train','calibrate','backtest') or m not in ('spot','futures') or b not in ('BTC','ETH'):raise ValueError('Trabajo inválido')
        if not self.job_lock.acquire(False):raise ValueError('Ya hay una investigación en ejecución')
        id=uuid.uuid4().hex[:12]
        with self.lock,self.db:self.db.execute('INSERT INTO jobs VALUES (?,?,?,?)',(id,time.time(),'ejecutando',json.dumps(dict(kind=kind,market=m,base=b))))
        def work():
            try:
                k=key(m,b)
                with self.lock:cfg=self.s['config'].copy();rows=self.rows(m,b);active=self.s['active'].get(k);model=self.model(active) if active else None;reserve=self.s['reserve'].get(k)
                if kind=='history':
                    end=int(time.time()//60)*60;start=end-2880*60;existing={r['t'] for r in rows};n=0
                    for a in range(start,end,480*60):
                        z=min(end,a+480*60)
                        if all(t in existing for t in range(a,z,60)):continue
                        n+=self.ingest(m,b,mx.candles(m,b,a,z),'historical_download')
                    result=dict(new_candles=n,note='48 horas; se reutilizan bloques completos. Huecos no se rellenan artificialmente.')
                elif kind=='train':
                    data_hash=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
                    with self.lock:previous=[json.loads(r[0]) for r in self.db.execute('SELECT payload FROM models WHERE m=? AND b=?',(m,b))]
                    sizes=[6,16,8,1] if architecture=='deep' else [6,8,1]
                    if any(x['data_hash']==data_hash and x.get('architecture',[6,8,1])==sizes for x in previous):raise ValueError('Ya existe candidato de esta arquitectura para estos datos; se evita repetir entrenamiento')
                    excluded=reserve if isinstance(reserve,list) else []
                    result=research.train(rows,m,b,incumbent=model,excluded=excluded,architecture=architecture)
                    with self.lock:sp=self.s['specs'].get(k)
                    if sp:
                        result['economic_evaluation']={'rules':research.backtest(rows,cfg,sp,m,start=result['reserve']),'neural':research.backtest(rows,cfg,sp,m,result,start=result['reserve'])}
                    folder=self.path.parent/'models'/id;folder.mkdir(parents=True,exist_ok=True)
                    (folder/'model.json').write_text(json.dumps(result,indent=2),encoding='utf-8');(folder/'dataset.json').write_text(json.dumps(rows),encoding='utf-8');(folder/'config.json').write_text(json.dumps(cfg),encoding='utf-8')
                    with self.lock,self.db:
                        self.s['reserve'][k]=excluded+[result['reserved_block']];self.db.execute('INSERT INTO models VALUES (?,?,?,?)',(id,m,b,json.dumps(result)));self.save()
                    result={'model_id':id,'architecture':result['architecture'],'report':result['report']}
                elif kind=='calibrate':
                    if not model or self.s['policy'].get(k)!='neural':raise ValueError('Activa primero el modelo neuronal del mercado seleccionado.')
                    excluded=reserve if isinstance(reserve,list) else []
                    result=research.calibrate(rows,model,active,excluded)
                    folder=self.path.parent/'models'/id;folder.mkdir(parents=True,exist_ok=True)
                    (folder/'model.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
                    (folder/'dataset.json').write_text(json.dumps(rows),encoding='utf-8')
                    (folder/'config.json').write_text(json.dumps(cfg),encoding='utf-8')
                    with self.lock,self.db:
                        self.s['reserve'][k]=excluded+[result['reserved_block']]
                        self.db.execute('INSERT INTO models VALUES (?,?,?,?)',(id,m,b,json.dumps(result)));self.save()
                    result={'model_id':id,'parent_model':active,'calibration_report':result['calibration_report'],'note':'Versión calibrada guardada. Revisa la comparación antes de activarla; no se cambió la política activa.'}
                else:
                    with self.lock:
                        if self.s['policy'].get(k,'rules')!='neural':model=None;active=None
                    with self.lock:sp=self.s['specs'].get(k)
                    if not sp:sp=mx.specs(m,b)
                    if len(rows)<100:raise ValueError('Descargue al menos 100 velas')
                    # Neural backtest is restricted to reserved test period.
                    result=research.backtest(rows,cfg,sp,m,model,model['reserve'] if model else None)
                    result.update(policy='neural' if model else 'rules',model=active,config=cfg,spec=sp,data_hash=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest())
                    folder=self.path.parent/'research'/id;folder.mkdir(parents=True,exist_ok=True)
                    (folder/'dataset.json').write_text(json.dumps(rows),encoding='utf-8');(folder/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
                with self.lock,self.db:self.db.execute('UPDATE jobs SET status=?,payload=? WHERE id=?',('terminado',json.dumps(dict(kind=kind,market=m,base=b,result=result)),id))
            except Exception as e:
                with self.lock,self.db:self.db.execute('UPDATE jobs SET status=?,payload=? WHERE id=?',('error',json.dumps(dict(kind=kind,market=m,base=b,error=str(e))),id))
            finally:self.job_lock.release()
        threading.Thread(target=work,daemon=True).start();return {'id':id}
    def snapshot(self):
        with self.lock:
            s=json.loads(json.dumps(self.s));s['equity']=self.equity();s['accounting_ok']=not self.accounting_error();s['exposure']=sum(p['nominal'] for p in s['positions'])
            for p in s['positions']:p['unrealized']=self.unrealized(p)
            s['connection']=mx.connection_status()
            s['series']={};s['quality']={}
            for m in s['config']['markets']:
                for b in s['config']['symbols']:
                    k=key(m,b);rows=self.rows(m,b);s['series'][k]=rows[-120:]
                    s['quality'][k]={'candles':len(rows),'gaps':sum(max(0,int((z['t']-a['t'])/60)-1) for a,z in zip(rows,rows[1:])),'block':self.guard(k),'sources':{r[0]:r[1] for r in self.db.execute('SELECT source,count(*) FROM candles WHERE m=? AND b=? GROUP BY source',(m,b))}}
            s['events']=[dict(id=r['id'],t=r['t'],kind=r['kind'],data=json.loads(r['payload'])) for r in self.db.execute('SELECT * FROM events ORDER BY id DESC LIMIT 200')]
            # Keep executions independent of the noisy decision/event window.
            s['trade_events']=[]
            for r in self.db.execute("SELECT * FROM events WHERE kind='fill' ORDER BY id DESC LIMIT 500").fetchall():
                data=json.loads(r['payload'])
                position=data.get('position') or {}
                if not position:
                    order=self.db.execute("SELECT payload FROM events WHERE kind='order' AND json_extract(payload,'$.id')=? ORDER BY id DESC LIMIT 1",(data.get('id'),)).fetchone()
                    if order:position=json.loads(order[0]).get('position') or {}
                data['key']=position.get('key') if isinstance(position,dict) else None
                s['trade_events'].append(dict(id=r['id'],t=r['t'],kind='fill',data=data))
            # Latest per-market records must not vanish behind a global 200-event
            # window, or silently display a previously selected model.
            s['latest_predictions']={};s['signal_summary']={};now=time.time()
            for k in s['quality']:
                policy=s['policy'].get(k,'rules');active=s['active'].get(k) if policy=='neural' else None
                row=self.db.execute("SELECT * FROM events WHERE kind='prediction' AND json_extract(payload,'$.key')=? AND json_extract(payload,'$.model')=? ORDER BY id DESC LIMIT 1",(k,active)).fetchone() if active else None
                if row:s['latest_predictions'][k]=dict(id=row['id'],t=row['t'],kind=row['kind'],data=json.loads(row['payload']))
                a=s['analysis'].get(k)
                matching=a and a['policy']==policy and a['model']==active
                item=dict(a) if matching else dict(key=k,policy=policy,model=active,signal_action='UNAVAILABLE',explanation='Esperando evaluación de la política seleccionada',market_time=None,probability=None)
                block=self.guard(k,now)
                if not s['collecting']:block='Recopilación detenida; valores históricos'
                elif not matching:block='Esperando evaluación de la política seleccionada'
                elif a.get('data_reason'):block=a['data_reason']
                elif not a['market_time'] or now-a['market_time']>60: block='Velas caducadas; última señal histórica'
                item['fresh']=matching and bool(a.get('market_time')) and 0<=now-a['market_time']<=60 and not block
                item['block']=block
                item['entries_enabled']=s['entries'];item['management_enabled']=s['managing']
                row=self.db.execute("SELECT * FROM events WHERE kind='decision' AND json_extract(payload,'$.key')=? ORDER BY id DESC LIMIT 1",(k,)).fetchone()
                item['last_decision']=dict(t=row['t'],**json.loads(row['payload'])) if row else None
                s['signal_summary'][k]=item
            s['models']=[dict(id=r['id'],market=r['m'],base=r['b'],data=json.loads(r['payload'])) for r in self.db.execute('SELECT * FROM models ORDER BY rowid DESC')]
            s['jobs']=[dict(id=r['id'],t=r['t'],status=r['status'],data=json.loads(r['payload'])) for r in self.db.execute('SELECT * FROM jobs ORDER BY t DESC LIMIT 30')]
            return s
