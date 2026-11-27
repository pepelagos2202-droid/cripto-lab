"""Offline, reproducible end-to-end demonstration. Synthetic fixtures ONLY.
Run: python demo_signals.py --output evidence/demo-signals.json
Never opens the user's database and never makes a network request.
"""
import argparse,json,math,tempfile
from pathlib import Path
from unittest.mock import patch
from engine import Engine

NOW=1700000040
def candles(up=False):
    return [dict(t=NOW-(30-i)*60,o=100+i*.1 if up else 100,c=100+i*.1 if up else 100,h=(100+i*.1 if up else 100)+.05,l=(100+i*.1 if up else 100)-.05,v=10) for i in range(30)]
def specification():
    return dict(step=.00001,min_qty=.00001,size=1,tick=.01,min_notional=1,max_notional=1e8,max_qty=1e8,fee=.0005,max_leverage=1,received=NOW)
def fixed_network(probability):
    # Deliberately untrained constant fixture, ONLY to verify policy wiring.
    return dict(market='spot',base='BTC',mean=[0]*6,scale=[1]*6,w1=[[0]*6 for _ in range(8)],b1=[0]*8,w2=[0]*8,b2=math.log(probability/(1-probability)))
def run_demo():
    cases=[]
    with tempfile.TemporaryDirectory() as folder,patch('engine.time.time',return_value=NOW):
        for name,up,probability,pause,stale,gap,expected in [
            ('Reglas: mercado plano',False,None,False,False,False,'WAIT'),
            ('Reglas: subida suficiente',True,None,False,False,False,'BUY'),
            ('Reglas: señal positiva pero entradas pausadas',True,None,True,False,False,'WAIT'),
            ('Red fixture: 0.55 bajo umbral',False,.55,False,False,False,'WAIT'),
            ('Red fixture: 0.75 sobre umbral',False,.75,False,False,False,'BUY'),
            ('Velas caducadas',True,None,False,True,False,'WAIT'),
            ('Hueco en ventana de variables',True,None,False,False,True,'WAIT')]:
            path=Path(folder)/(str(len(cases))+'.sqlite');e=Engine(path)
            e.command('config',{'markets':['spot'],'symbols':['BTC']});e.command('collect');e.command('start')
            if pause:e.command('pause')
            rows=candles(up)
            if stale:
                for r in rows:r['t']-=600
            if gap:rows.pop(-5)
            if probability is not None:
                with e.db:e.db.execute('INSERT INTO models VALUES (?,?,?,?)',('synthetic-fixture','spot','BTC',json.dumps(fixed_network(probability))))
                e.command('policy',{'key':'spot:BTC','policy':'neural','model':'synthetic-fixture'})
            quote=dict(bid=rows[-1]['c'],ask=rows[-1]['c']+.01,received=NOW,market_time=None)
            with patch('engine.mx.specs',return_value=specification()),patch('engine.mx.candles',return_value=rows),patch('engine.mx.quote',return_value=quote):e.cycle()
            s=e.snapshot();a=s['signal_summary']['spot:BTC'];d=a['last_decision'];fills=[v for v in s['events'] if v['kind']=='fill']
            assert d['action']==expected,(name,d)
            assert len(fills)==(1 if expected=='BUY' else 0)
            assert s['accounting_ok']
            cases.append(dict(case=name,inputs={'synthetic':True,'first_close':rows[0]['c'],'last_close':rows[-1]['c'],'last_six_closes':[r['c'] for r in rows[-6:]],'features':a['features'],'fixture_probability':probability},expected=expected,actual=d['action'],signal=a['signal_action'],reason=d['reason'],explanation=a['explanation'],fills=len(fills),accounting_ok=True))
            if expected=='BUY' and probability is None:
                before=len(fills);e.db.close();e=Engine(path)
                with patch('engine.mx.specs',return_value=specification()),patch('engine.mx.candles',return_value=rows),patch('engine.mx.quote',return_value=quote):e.cycle()
                assert len([v for v in e.snapshot()['events'] if v['kind']=='fill'])==before
                cases.append(dict(case='Reinicio con la misma vela',expected='SIN DUPLICAR',actual='SIN DUPLICAR',positions=len(e.s['positions']),accounting_ok=not e.accounting_error()))
                quote=dict(quote,bid=95,ask=95.01)
                with patch('engine.mx.candles',return_value=rows),patch('engine.mx.quote',return_value=quote):e.cycle()
                s=e.snapshot();sold=next(v for v in s['events'] if v['kind']=='decision' and v['data'].get('action')=='SELL')
                assert not s['positions'] and s['accounting_ok']
                cases.append(dict(case='Stop tras caída a bid 95',inputs={'bid':95},expected='SELL',actual=sold['data']['action'],reason=sold['data']['reason'],positions=0,realized=s['realized'],accounting_ok=True))
            e.db.close()
    return dict(environment='SIMULACIÓN OFFLINE · datos sintéticos en bases temporales; redes fixture no entrenadas',cases=cases,passed=len(cases))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=Path('evidence/demo-signals.json'));args=parser.parse_args()
    result=run_demo();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    for c in result['cases']:print(c['case'],':',c['expected'],'=',c['actual'])
    print('PASS:',result['passed'],'casos. Sin tocar la base operativa.')
