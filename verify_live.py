"""Explicit public-data integration check. Never submits real exchange orders.
Uses a separate database; local test trades do not affect dashboard capital.
"""
import json,time,argparse
from pathlib import Path
from engine import Engine
import market as mx
import research

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=Path('data/verification'));args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    e=Engine(args.output/'integration.sqlite');report={'time_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'checks':{},'note':'Datos reales; sin envío de órdenes. Base separada para verificación.'}
    try:
        for m in ('spot','futures'):
            try:
                sp=mx.specs(m,'BTC');q=mx.quote(m,'BTC');r=mx.candles(m,'BTC',int(time.time()//60)*60-1800,int(time.time()//60)*60)
                e.ingest(m,'BTC',r,'historical_download')
                with e.lock,e.db:e.s['specs'][m+':BTC']=sp;e.s['quotes'][m+':BTC']=q;e.save()
                report['checks'][m]={'status':'ok','candles':len(r),'spec':sp,'quote':q}
            except Exception as ex:report['checks'][m]={'status':'blocked','error':str(ex)}
        if report['checks']['spot']['status']=='ok':
            end=int(time.time()//60)*60
            for a in range(end-2880*60,end,480*60):e.ingest('spot','BTC',mx.candles('spot','BTC',a,min(end,a+480*60)),'historical_download')
            rows=e.rows('spot','BTC');model=research.train(rows,'spot','BTC');sp=e.s['specs']['spot:BTC']
            report['research']={'candles':len(rows),'model':model,'rules_backtest':research.backtest(rows,e.s['config'],sp,'spot',start=model['reserve']),'neural_backtest':research.backtest(rows,e.s['config'],sp,'spot',model,start=model['reserve'])}
            (args.output/'dataset.json').write_text(json.dumps(rows),encoding='utf-8')
            (args.output/'model.json').write_text(json.dumps(model,indent=2),encoding='utf-8')
    except Exception as ex:report['integration_error']=str(ex)
    finally:
        (args.output/'live_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');e.db.close()
    print(json.dumps({'checks':{k:{'status':v['status'],'error':v.get('error')} for k,v in report['checks'].items()},'research_candles':report.get('research',{}).get('candles'),'error':report.get('integration_error')},indent=2))
if __name__=='__main__':main()
