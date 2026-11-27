"""Read-only reporting over the complete local execution ledger."""
import csv, io, json, math
from datetime import datetime, timezone, timedelta

LOCAL = timezone(timedelta(hours=-6))

def report(db, params):
    def number(name, default):
        value=float(params.get(name, default))
        if not math.isfinite(value):raise ValueError('Fecha inválida')
        return value
    start,end=number('from',0),number('to',32503680000)
    if end<=start:raise ValueError('El final debe ser posterior al inicio')
    key=params.get('market','');direction=params.get('direction','');effect=params.get('effect','')
    if key not in ('','spot:BTC','spot:ETH','futures:BTC','futures:ETH'):raise ValueError('Mercado inválido')
    if direction not in ('','long','short') or effect not in ('','open','close'):raise ValueError('Filtro inválido')
    # Reconstruct old opening records without changing the ledger.
    orders={}
    for row in db.execute("SELECT payload FROM events WHERE kind='order' ORDER BY id"):
        d=json.loads(row[0]);p=d.get('position')
        if isinstance(p,dict):orders[d['id']]=p
    rows=[]
    for row in db.execute("SELECT id,t,payload FROM events WHERE kind='fill' AND t>=? AND t<? ORDER BY id",(start,end)):
        d=json.loads(row[2]);p=d.get('position')
        p=p if isinstance(p,dict) else orders.get(d.get('id'),{})
        market=p.get('key',d.get('key','desconocido'))
        side='short' if d.get('direction',p.get('direction',1))==-1 else 'long'
        action=d.get('effect') or ('close' if isinstance(d.get('net'),(int,float)) else 'open')
        if key and market!=key or direction and side!=direction or effect and action!=effect:continue
        rows.append(dict(event_id=row[0],t=row[1],date=datetime.fromtimestamp(row[1],LOCAL).isoformat(),market=market,direction=side,effect=action,side=d.get('side'),price=d.get('price'),qty=d.get('qty'),fee=d.get('fee',0),net=d.get('net'),reason=d.get('reason') or ('Entrada '+p.get('policy','registrada') if action=='open' else 'No registrado'),model=p.get('model'),policy=p.get('policy'),gross=d.get('gross'),duration_seconds=max(0,row[1]-p['opened']) if action=='close' and isinstance(p.get('opened'),(int,float)) else None))
    closed=[r for r in rows if isinstance(r['net'],(int,float))]
    wins=sum(r['net']>0 for r in closed);losses=sum(r['net']<0 for r in closed)
    summary=dict(executions=len(rows),opens=sum(r['effect']=='open' for r in rows),closes=len(closed),wins=wins,losses=losses,flat=len(closed)-wins-losses,fees=sum(r['fee'] for r in rows),net=sum(r['net'] for r in closed),win_rate=wins/len(closed)*100 if closed else None,profit=sum(max(0,r['net']) for r in closed),loss=sum(min(0,r['net']) for r in closed))
    return dict(rows=rows,summary=summary,diagnostics=diagnostics(closed),note='Registro completo filtrado. Neto de cierres incluye comisión de entrada y salida; comisiones mostradas corresponden solo a ejecuciones dentro del filtro. No restarlas otra vez. Fechas UTC−06; final exclusivo. Cantidad Futures en contratos; Spot en moneda base.')

def csv_bytes(result):
    stream=io.StringIO(newline='');fields=['event_id','date','market','direction','effect','side','price','qty','fee','net','reason','model','policy','gross','duration_seconds']
    writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader()
    for row in result['rows']:
        writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r')) else v) for k,v in row.items() if k in fields})
    return ('\ufeff'+stream.getvalue()).encode('utf-8')


def diagnostics(closed):
    def stats(items):
        nets=[r['net'] for r in items]
        positive=sum(max(0,n) for n in nets);negative=-sum(min(0,n) for n in nets)
        known=[r for r in items if isinstance(r.get('gross'),(int,float))]
        durations=[r['duration_seconds'] for r in items if r.get('duration_seconds') is not None]
        return dict(closes=len(items),net=sum(nets),expectancy=sum(nets)/len(nets) if nets else None,
                    profit_factor=positive/negative if negative else None,
                    gross=sum(r['gross'] for r in known) if known else None,
                    roundtrip_fees=sum(r['gross']-r['net'] for r in known) if known else None,
                    cost_sample=len(known),cost_flipped=sum(r['gross']>0 and r['net']<=0 for r in known),
                    average_seconds=sum(durations)/len(durations) if durations else None,
                    duration_sample=len(durations),quick_closes=sum(t<=120 for t in durations))
    groups={};reasons={}
    for r in closed:
        groups.setdefault(r['market']+' / '+r['direction'],[]).append(r)
        reasons.setdefault(r['reason'],[]).append(r)
    return dict(total=stats(closed),groups=[dict(label=k,**stats(v)) for k,v in sorted(groups.items())],
                reasons=[dict(label=k,**stats(v)) for k,v in sorted(reasons.items())],
                note='Diagnóstico descriptivo de cierres filtrados, no predicción. Bruto ya incluye precios simulados con spread/deslizamiento; antes de comisiones. Costes completos solo para cierres con bruto registrado. Mezcla versiones si no se restringe el periodo. Factor de beneficio sin pérdidas: no definido.')
