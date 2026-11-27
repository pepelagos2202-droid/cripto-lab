"""Small reproducible 6→8→1 MLP. No third-party dependencies or hidden service."""
import math, random, statistics, hashlib, json, time

FEATURES=['retorno 1m','retorno 5m','retorno 20m','volatilidad 20m','rango de vela','volumen relativo 20m']
HORIZON=5

def features(rows):
    if len(rows)<21 or any(b['t']-a['t']!=60 for a,b in zip(rows[-21:],rows[-20:])): return None
    w=rows[-21:]; c=w[-1]['c']; returns=[math.log(b['c']/a['c']) for a,b in zip(w,w[1:])]
    v=statistics.mean(r['v'] for r in w[:-1])
    return [math.log(c/w[-2]['c']),math.log(c/w[-6]['c']),math.log(c/w[0]['c']),statistics.pstdev(returns),(w[-1]['h']-w[-1]['l'])/c,w[-1]['v']/v-1 if v else 0]

def rule(x): return 1 if x[1]>0.0005 and x[2]>0 else 0

def neural_signal(prob,cfg,market):
    if prob>=cfg.get('long_threshold',.6):return 1
    if market=='futures' and prob<=cfg.get('short_threshold',.4):return -1
    return 0

def forward(model,x):
    z=[max(-8,min(8,(v-m)/s)) for v,m,s in zip(x,model['mean'],model['scale'])]
    hidden=[]
    if 'layers' in model:
        values=z
        for layer in model['layers'][:-1]:
            values=[math.tanh(sum(w*v for w,v in zip(row,values))+bias) for row,bias in zip(layer['weights'],layer['biases'])]
            hidden.append(values)
        output=model['layers'][-1]
        logit=sum(w*v for w,v in zip(output['weights'][0],values))+output['biases'][0]
    else:
        h=[math.tanh(sum(a*b for a,b in zip(w,z))+b) for w,b in zip(model['w1'],model['b1'])]
        hidden=[h]
        logit=sum(a*b for a,b in zip(h,model['w2']))+model['b2']
    p=1/(1+math.exp(-max(-30,min(30,logit))))
    raw=p
    if model.get('calibrator'):p=calibrated_probability(model['calibrator'],raw)
    return p,{'inputs':x,'standardized':z,'hidden':hidden[-1],'hidden_layers':hidden,'output':[raw],'raw_probability':raw,'calibrated_probability':p if model.get('calibrator') else None}

def deep_gradients(model,x,y):
    p,activation=forward(model,x)
    values=[activation['standardized'],*activation['hidden_layers'],[activation['raw_probability']]]
    deltas=[None]*len(model['layers']);deltas[-1]=[activation['raw_probability']-y]
    for i in range(len(deltas)-2,-1,-1):
        next_weights=model['layers'][i+1]['weights']
        deltas[i]=[(1-v*v)*sum(row[j]*delta for row,delta in zip(next_weights,deltas[i+1])) for j,v in enumerate(values[i+1])]
    return [dict(weights=[[delta*v for v in values[i]] for delta in ds],biases=ds) for i,ds in enumerate(deltas)]

def deep_step(model,x,y):
    # Compute every gradient before updating any layer's weights.
    gradients=deep_gradients(model,x,y)
    for layer,grad in zip(model['layers'],gradients):
        for j,row in enumerate(layer['weights']):
            for k,w in enumerate(row):row[k]-=.015*(grad['weights'][j][k]+.001*w)
            layer['biases'][j]-=.015*grad['biases'][j]

def calibrated_probability(calibrator,p):
    logit=math.log(max(1e-12,p)/max(1e-12,1-p))
    z=calibrator['a']*logit+calibrator['b']
    return 1/(1+math.exp(-max(-30,min(30,z))))

def reliability(ys,ps):
    bins=[]
    for i in range(10):
        pairs=[(y,p) for y,p in zip(ys,ps) if min(9,int(p*10))==i]
        if pairs:bins.append(dict(lower=i/10,upper=(i+1)/10,n=len(pairs),predicted=statistics.mean(p for y,p in pairs),observed=statistics.mean(y for y,p in pairs)))
    return bins

def fit_sigmoid(ys,ps):
    # Fixed optimizer and regularization: evaluation labels never choose parameters.
    xs=[math.log(max(1e-12,p)/max(1e-12,1-p)) for p in ps]
    a,b=1.,0.
    rate=.2/(1+statistics.mean(x*x for x in xs))
    for _ in range(2500):
        errors=[1/(1+math.exp(-max(-30,min(30,a*x+b))))-y for x,y in zip(xs,ys)]
        a-=rate*(sum(e*x for e,x in zip(errors,xs))/len(xs)+.001*a)
        b-=rate*sum(errors)/len(xs)
    return dict(method='sigmoid-logit-v1',a=a,b=b)

def calibration_parts(rows,model,excluded=None):
    ranges=[v['range'][1] for v in model['report'].values() if isinstance(v,dict) and 'range' in v]
    cutoff=max([model['train_end'],*ranges,model.get('calibration_end',0)])
    candidates=[s for s in dataset(rows) if s['t']-1200>cutoff and not any(s['t']-1200<=end and s['end']>=start for start,end in (excluded or []))]
    # Non-overlapping five-minute outcomes; purge feature windows across the split.
    spaced=[]
    for s in candidates:
        if not spaced or s['t']>spaced[-1]['end']:spaced.append(s)
    split=len(spaced)//2
    fit=spaced[:split]
    test=[s for s in spaced[split:] if fit and s['t']-1200>fit[-1]['end']]
    return fit,test

def calibrate(rows,model,parent_id,excluded=None):
    if model.get('calibrator'):raise ValueError('Este modelo ya tiene calibrador. Selecciona una versión sin calibrar para crear otra evaluación.')
    fit,test=calibration_parts(rows,model,excluded)
    if min(len(fit),len(test))<100:
        raise ValueError(f'Datos insuficientes para calibrar: {len(fit)}/100 ejemplos de ajuste y {len(test)}/100 de prueba posterior. Conserva este modelo y recopila datos nuevos posteriores a su evaluación; descargar el mismo histórico no basta.')
    if any(min(sum(s['y'] for s in part),len(part)-sum(s['y'] for s in part))<20 for part in (fit,test)):
        raise ValueError('Datos insuficientes: se requieren al menos 20 subidas y 20 no-subidas en cada bloque.')
    ys=[s['y'] for s in fit];ps=[forward(model,s['x'])[0] for s in fit]
    calibrator=fit_sigmoid(ys,ps)
    yt=[s['y'] for s in test];raw=[forward(model,s['x'])[0] for s in test];adjusted=[calibrated_probability(calibrator,p) for p in raw]
    before,after=metrics(yt,raw),metrics(yt,adjusted)
    improved=after['brier']<before['brier'] and after['log_loss']<before['log_loss']
    result=json.loads(json.dumps(model))
    result.update(calibrator=calibrator,parent_model=parent_id,created=time.time(),version=model.get('version','mlp-v1')+'-calibrated',calibration='Calibración sigmoide experimental; no garantiza probabilidades fiables fuera del periodo evaluado',calibration_end=test[-1]['end'],calibration_data_hash=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest())
    result['calibration_report']=dict(fit_n=len(fit),test_n=len(test),fit_range=[fit[0]['t']-1200,fit[-1]['end']],test_range=[test[0]['t']-1200,test[-1]['end']],before=before,after=after,raw_bins=reliability(yt,raw),calibrated_bins=reliability(yt,adjusted),improved=improved,note='Mejoraron Brier y pérdida logarítmica en esta prueba; no demuestra rentabilidad.' if improved else 'No mejoraron ambas métricas. Calibrador ajustado, sin mejora demostrada en esta prueba.',fit_times=[s['t'] for s in fit],test_times=[s['t'] for s in test])
    result['report']['evidence']=result['calibration_report']['note']
    # Future training must exclude both blocks; a new backtest starts after fitting.
    result['reserved_block']=[fit[0]['t']-1200,test[-1]['end']]
    result['reserve']=test[0]['t']
    result.pop('economic_evaluation',None)
    return result

def metrics(ys,ps):
    n=len(ys)
    if not n:return {'n':0}
    tp=sum(y==1 and p>=.5 for y,p in zip(ys,ps));tn=sum(y==0 and p<.5 for y,p in zip(ys,ps));pos=sum(ys);pred=sum(p>=.5 for p in ps)
    return dict(n=n,accuracy=(tp+tn)/n,precision=tp/pred if pred else None,recall=tp/pos if pos else None,balanced_accuracy=(tp/pos+tn/(n-pos))/2 if 0<pos<n else None,brier=sum((p-y)**2 for y,p in zip(ys,ps))/n,log_loss=-sum(y*math.log(max(p,1e-9))+(1-y)*math.log(max(1-p,1e-9)) for y,p in zip(ys,ps))/n,positive_rate=pos/n)

def dataset(rows):
    out=[]
    for i in range(20,len(rows)-HORIZON):
        x=features(rows[i-20:i+1])
        if x is None or rows[i+HORIZON]['t']-rows[i]['t']!=60*HORIZON:continue
        out.append({'x':x,'y':int(rows[i+HORIZON]['c']>rows[i]['c']),'t':rows[i]['t'],'end':rows[i+HORIZON]['t'],'i':i})
    return out

def train(rows,market,base,reserve=None,incumbent=None,excluded=None,architecture='classic'):
    if architecture not in ('classic','deep'):raise ValueError('Arquitectura no válida')
    samples=dataset(rows)
    # Permanently exclude previous reserved blocks, including overlapping feature
    # windows and forward labels. New batches can still learn from later data.
    excluded=excluded or []
    samples=[s for s in samples if not any(s['t']-20*60<=end and s['end']>=start for start,end in excluded)]
    if len(samples)<600:raise ValueError('Se requieren al menos 625 velas continuas y 600 etiquetas conocidas')
    # A chronological test block is sealed for each candidate.
    cutoff=reserve or samples[int(len(samples)*.8)]['t']
    dev=[s for s in samples if s['end']<cutoff]
    test=[s for s in samples if s['t']>=cutoff]
    if not dev or not test:raise ValueError('Periodos insuficientes tras purga temporal')
    split=dev[int(len(dev)*.75)]['t']
    tr=[s for s in dev if s['end']<split]; va=[s for s in dev if s['t']>=split]
    if min(len(tr),len(va),len(test))<60:raise ValueError('Periodos insuficientes tras purga temporal')
    rng=random.Random(42)
    model=dict(mean=[statistics.mean(s['x'][j] for s in tr) for j in range(6)],scale=[max(1e-8,statistics.pstdev(s['x'][j] for s in tr)) for j in range(6)],w1=[[rng.gauss(0,.2) for _ in range(6)] for _ in range(8)],b1=[0.]*8,w2=[rng.gauss(0,.2) for _ in range(8)],b2=0.)
    sizes=[6,16,8,1] if architecture=='deep' else [6,8,1]
    if architecture=='deep':
        rng=random.Random(42)
        model={k:model[k] for k in ('mean','scale')}
        model['layers']=[dict(weights=[[rng.gauss(0,math.sqrt(2/(a+b))) for _ in range(a)] for _ in range(b)],biases=[0.]*b) for a,b in zip(sizes,sizes[1:])]
    best=None; best_loss=float('inf')
    for epoch in range(35):
        for s in tr:
            if architecture=='deep':
                deep_step(model,s['x'],s['y'])
                continue
            p,a=forward(model,s['x']); err=p-s['y']; old=model['w2'][:]
            for j in range(8):
                model['w2'][j]-=.015*(err*a['hidden'][j]+.001*old[j])
                delta=err*old[j]*(1-a['hidden'][j]**2)
                for k in range(6): model['w1'][j][k]-=.015*(delta*a['standardized'][k]+.001*model['w1'][j][k])
                model['b1'][j]-=.015*delta
            model['b2']-=.015*err
        loss=metrics([s['y'] for s in va],[forward(model,s['x'])[0] for s in va])['log_loss']
        if loss<best_loss: best_loss=loss; best=json.loads(json.dumps(model)); best['epoch']=epoch+1
    prior=sum(s['y'] for s in tr)/len(tr)
    report={}
    for name,part in [('train',tr),('validation',va),('test',test)]:
        ys=[s['y'] for s in part]
        report[name]={'network':metrics(ys,[forward(best,s['x'])[0] for s in part]),'prior':metrics(ys,[prior]*len(part)),'momentum':metrics(ys,[.75 if s['x'][0]>0 else .25 for s in part]),'range':[part[0]['t'],part[-1]['end']]}
    incumbent_end=max([incumbent.get('train_end',0),incumbent.get('calibration_end',0),*[v['range'][1] for v in incumbent.get('report',{}).values() if isinstance(v,dict) and 'range' in v]]) if incumbent else 0
    if incumbent and va[0]['t']-1200>incumbent_end:
        report['incumbent_validation']=metrics([s['y'] for s in va],[forward(incumbent,s['x'])[0] for s in va])
    comparator=report.get('incumbent_validation',report['validation']['prior'])['brier']
    report['candidate_better']=report['validation']['network']['brier']<comparator-.01 and len(va)>=200
    report['evidence']='Mejora descriptiva en validación; no demuestra rentabilidad ni significancia estadística.' if report['candidate_better'] else 'Evidencia insuficiente para considerar superior al candidato.'
    best.update(market=market,base=base,created=time.time(),seed=42,features=FEATURES,horizon=HORIZON,reserve=cutoff,reserved_block=[test[0]['t']-20*60,test[-1]['end']],excluded_blocks=excluded,sample_times={'train':[s['t'] for s in tr],'validation':[s['t'] for s in va],'test':[s['t'] for s in test]},validation_start=split,train_end=tr[-1]['end'],data_hash=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),report=report,architecture=sizes,version='mlp-v2' if architecture=='deep' else 'mlp-v1',calibration='Sin calibrador; salida sigmoide experimental, no probabilidad validada')
    return best

def backtest(rows,cfg,spec,market,model=None,start=None):
    from market import size_order,rounded
    cash=cfg['capital']*(cfg['spot_pct']/100 if market=='spot' else 1-cfg['spot_pct']/100)
    initial=cash;p=None;trades=[];curve=[];rejected=0;peak=cash;drawdown=0;day=None;day_equity=cash
    spread=cfg['history_spread_bps']/20000
    def close_at(position,price,t,reason):
        d=position.get('direction',1)
        px=rounded(price*(1-d*spread)*(1-d*cfg['slippage_bps']/10000),spec['tick'],d==-1)
        gross=(px-position['price'])*position['units']*d
        fee=px*position['units']*position['fee_rate']
        trades.append(dict(entry=position['t'],exit=t,direction=d,pnl=gross-position['fee']-fee,reason=reason))
        return position['margin']+gross-fee
    def intrabar(position,r):
        d=position.get('direction',1)
        stop=position['price']*(1-d*cfg['stop_pct']/100)
        target=position['price']*(1+d*cfg['target_pct']/100)
        if (r['l']<=stop if d==1 else r['h']>=stop):return stop,'stop (prioridad conservadora)'
        if (r['h']>=target if d==1 else r['l']<=target):return target,'objetivo'
        return None,None
    for i in range(21,len(rows)):
        r=rows[i];prev=rows[i-1]
        if start and r['t']<start:continue
        x=features(rows[i-21:i])
        signal=rule(x) if x and model is None else neural_signal(forward(model,x)[0],cfg,market) if x else None
        if int(r['t']//86400)!=day:
            day=int(r['t']//86400);day_equity=cash+(p['margin']+(r['o']-p['price'])*p['units']*p.get('direction',1) if p else 0)
        if p:
            d=p.get('direction',1);move=(r['o']/p['price']-1)*100*d
            reason='stop/gap' if move<=-cfg['stop_pct'] else 'objetivo/gap' if move>=cfg['target_pct'] else None
            exitpx=r['o']
            # Decisions known at the open must precede the later intrabar path.
            if not reason and r['t']-p['t']>=cfg['max_minutes']*60:exitpx,reason=r['o'],'tiempo'
            if not reason and signal is not None and signal!=d:exitpx,reason=r['o'],'señal'
            if not reason:exitpx,reason=intrabar(p,r)
            if reason:cash+=close_at(p,exitpx,r['t'],reason);p=None
        elif x and signal in (-1,1) and r['t']-prev['t']==60:
            try:
                if cfg['daily_loss'] and day_equity-cash>=cfg['daily_loss']:raise ValueError('pérdida diaria')
                candidate=size_order(cfg,spec,r['o']*(1+signal*spread),cash,market,direction=signal)
                if candidate['margin']+candidate['fee']>cash or candidate['nominal']>cfg['max_exposure']:raise ValueError('capital/exposición')
                p=candidate;cash-=p['margin']+p['fee'];p['t']=r['t']
            except ValueError:p=None;rejected+=1
            if p:
                exitpx,reason=intrabar(p,r)
                if reason:cash+=close_at(p,exitpx,r['t'],reason+' misma vela');p=None
        equity=cash+(p['margin']+(r['c']-p['price'])*p['units']*p.get('direction',1) if p else 0)
        peak=max(peak,equity);drawdown=max(drawdown,peak-equity);curve.append([r['t'],equity])
    return dict(initial=initial,equity=curve[-1][1] if curve else initial,net=(curve[-1][1] if curve else initial)-initial,max_drawdown_usdt=drawdown,trades=trades,rejected=rejected,open_position=p,curve=curve[::max(1,len(curve)//300)],assumptions='Spot long; Futures long/short neuronal, reglas solo long. Una posición por mercado. Entrada siguiente apertura; spread fijo, deslizamiento y comisión. Stop primero si ambos niveles se tocan. Sin funding/liquidación exacta. Posición final valorada, no cerrada. Investigación retrospectiva.')
