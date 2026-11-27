"""Interactive private READ diagnostic; credentials never saved or printed."""
import getpass,json,datetime,warnings
from pathlib import Path
from private_readonly import read

def diagnose(key,secret,reader=read):
    tests=[('spot_orders','spot','/api/v3/openOrders',None),('futures_orders','futures','/api/v1/private/order/list/open_orders',{'page_num':1,'page_size':100}),('futures_positions','futures','/api/v1/private/position/open_positions',None)]
    results=[]
    for label,market,path,params in tests:
        try:
            response=reader(market,path,key,secret,params)
            if not isinstance(response,list):raise ValueError('Respuesta con formato inesperado')
            results.append({'test':label,'endpoint':path,'status':'OK','returned_rows':len(response)})
        except ValueError as e:results.append({'test':label,'endpoint':path,'status':'ERROR','diagnostic':str(e)})
    return {'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'host':'api.mexc.com','same_credentials_for_all_tests':True,'tests':results,'note':'Solo lectura; sin claves, firmas, órdenes ni saldos en este informe. futures_orders consulta solo la primera página.'}

def main():
    print('Diagnóstico MEXC · SOLO LECTURA. Introduce las claves únicamente en esta ventana local.')
    # Refuse getpass fallback that could echo secrets on unsupported consoles.
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        try:
            key=getpass.getpass('API Key (oculta): ').strip()
            secret=getpass.getpass('Secret (oculto): ').strip()
        except getpass.GetPassWarning:raise SystemExit('No hay entrada oculta disponible. Abre diagnosticar_mexc.bat en una consola local.')
    if not key or not secret:raise SystemExit('Se requieren ambos campos. No se hizo ninguna consulta.')
    try:result=diagnose(key,secret)
    finally:key=secret=''
    target=Path(__file__).parent/'evidence'/'account-diagnostic.json';target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in result['tests']:print(r['test'],r['status'],r.get('diagnostic','Consulta aceptada'))
    print('Informe sin secretos:',target)
if __name__=='__main__':main()
