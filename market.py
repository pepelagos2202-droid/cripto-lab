"""MEXC public GET only. There is deliberately no authenticated/trade client."""
import json, time, urllib.request, urllib.parse, urllib.error, threading
from decimal import Decimal, ROUND_DOWN, ROUND_UP

_rate_lock=threading.Lock()
_rate_state={}

class RateLimited(ValueError):
    pass

def connection_status():
    with _rate_lock:
        now=time.monotonic()
        return [dict(market=m,path=p,retry_seconds=max(0,int(until-now+1))) for (m,p),(until,delay) in _rate_state.items() if until>now]

def futures_quotes(bases):
    """One fresh response per collection cycle; preserve its receive timestamp."""
    data=get('futures','/api/v1/contract/ticker')['data']
    received=time.time()
    if not isinstance(data,list):raise ValueError('Respuesta de tickers agrupados inválida')
    by_symbol={d.get('symbol'):d for d in data}
    result={}
    for base in bases:
        d=by_symbol.get(symbol('futures',base))
        if d is None:continue
        bid,ask,ts=float(d['bid1']),float(d['ask1']),float(d['timestamp'])/1000
        if not 0<bid<=ask:continue
        result[base]=dict(bid=bid,ask=ask,market_time=ts,received=received,raw=d)
    return result

def rate_limit(endpoint,retry_after=0):
    with _rate_lock:
        _,previous=_rate_state.get(endpoint,(0,0))
        delay=max(min(previous*2 if previous else 60,900),retry_after)
        _rate_state[endpoint]=(time.monotonic()+delay,delay)
    raise RateLimited(f'MEXC limita las consultas. Reintento automático en {int(delay)} s; no se usan precios antiguos para nuevas entradas.')

def get(market, path, **params):
    allowed = {'spot': ('https://api.mexc.com', {'/api/v3/exchangeInfo','/api/v3/klines','/api/v3/ticker/bookTicker','/api/v3/time'}),
               'futures': ('https://contract.mexc.com', {'/api/v1/contract/detail/country','/api/v1/contract/ticker','/api/v1/contract/kline/BTC_USDT','/api/v1/contract/kline/ETH_USDT'})}
    host, paths = allowed[market]
    if path not in paths: raise ValueError('Ruta no permitida')
    endpoint=(market,path)
    with _rate_lock:
        until,_=_rate_state.get(endpoint,(0,0))
    if time.monotonic()<until:
        raise RateLimited('MEXC limita las consultas. Esperando el reintento automático; no se envió otra petición.')
    url = host + path + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent':'CriptoLab-Simulation/1.0'}, method='GET')
    try:
        with urllib.request.urlopen(req, timeout=12) as r: data = json.load(r)
    except urllib.error.HTTPError as error:
        if error.code in (429,418):
            try:retry=float(error.headers.get('Retry-After','0'))
            except (ValueError,TypeError,AttributeError):retry=0
            rate_limit(endpoint,retry)
        raise
    if isinstance(data,dict) and str(data.get('code')) in ('510','429'):
        rate_limit(endpoint)
    if isinstance(data, dict) and (data.get('success') is False or data.get('code',0) not in (0,200)):
        raise ValueError('MEXC: '+str(data)[:250])
    with _rate_lock:_rate_state.pop(endpoint,None)
    return data

def symbol(market, base): return base+'USDT' if market=='spot' else base+'_USDT'

def specs(market, base):
    s = symbol(market,base)
    if market=='spot':
        d=get(market,'/api/v3/exchangeInfo',symbol=s)['symbols'][0]
        if str(d['status']) not in ('1','ENABLED') or not d['isSpotTradingAllowed'] or int(d.get('tradeSideType',1))!=1:
            raise ValueError('Mercado spot no disponible para ambas direcciones')
        if 'MARKET' not in d['orderTypes']: raise ValueError('Sin soporte de orden market')
        step=10**(-int(d['baseAssetPrecision']))
        result=dict(step=step,min_qty=float(d['baseSizePrecision']),size=1,tick=10**(-int(d['quotePrecision'])),min_notional=float(d['quoteAmountPrecisionMarket']),max_notional=float(d['maxQuoteAmountMarket']),max_qty=1e15,fee=float(d['takerCommission']),max_leverage=1)
        for f in d.get('filters',[]):
            if f['filterType'] in ('LOT_SIZE','MARKET_LOT_SIZE'):
                result.update(step=float(f['stepSize']),min_qty=float(f['minQty']),max_qty=float(f['maxQty']))
    else:
        d=get(market,'/api/v1/contract/detail/country',symbol=s)['data']
        if isinstance(d,list): d=next(x for x in d if x['symbol']==s)
        if d['state']!=0 or d['settleCoin']!='USDT': raise ValueError('Contrato no disponible')
        result=dict(step=float(d['volUnit']),min_qty=float(d['minVol']),size=float(d['contractSize']),tick=float(d['priceUnit']),min_notional=0,max_notional=1e15,max_qty=float(d['maxVol']),fee=float(d['takerFeeRate']),max_leverage=min(float(d['maxLeverage']),5))
    if min(result[k] for k in ('step','size','tick','min_qty'))<=0: raise ValueError('Especificaciones inválidas')
    result.update(raw=d,received=time.time(),market=market,base=base)
    return result

def quote(market,base):
    s=symbol(market,base)
    if market=='spot':
        d=get(market,'/api/v3/ticker/bookTicker',symbol=s)
        # This endpoint has no market timestamp. Never manufacture one.
        bid,ask,ts=float(d['bidPrice']),float(d['askPrice']),None
    else:
        d=get(market,'/api/v1/contract/ticker',symbol=s)['data']
        bid,ask,ts=float(d['bid1']),float(d['ask1']),float(d['timestamp'])/1000
    if not 0<bid<=ask: raise ValueError('Libro inválido')
    return dict(bid=bid,ask=ask,market_time=ts,received=time.time(),raw=d)

def candles(market,base,start,end):
    s=symbol(market,base)
    if market=='spot':
        d=get(market,'/api/v3/klines',symbol=s,interval='1m',startTime=int(start*1000),endTime=int(end*1000)-1,limit=500)
        rows=[dict(t=int(x[0])/1000,o=float(x[1]),h=float(x[2]),l=float(x[3]),c=float(x[4]),v=float(x[5])) for x in d]
    else:
        d=get(market,'/api/v1/contract/kline/'+s,interval='Min1',start=int(start),end=int(end)-1)['data']
        rows=[dict(t=int(t),o=float(d['open'][i]),h=float(d['high'][i]),l=float(d['low'][i]),c=float(d['close'][i]),v=float(d['vol'][i])) for i,t in enumerate(d['time'])]
    now=time.time()
    for r in rows:
        if not (0<r['l']<=min(r['o'],r['c'])<=max(r['o'],r['c'])<=r['h']) or r['v']<0: raise ValueError('Vela inválida')
    return [r for r in rows if start<=r['t']<end and r['t']+60<=now]

def rounded(value,step,up=False):
    d,s=Decimal(str(value)),Decimal(str(step))
    return float((d/s).to_integral_value(rounding=ROUND_UP if up else ROUND_DOWN)*s)

def size_order(cfg,spec,ask,equity,market,direction=1):
    if direction not in (-1,1) or (direction==-1 and market!='futures'):raise ValueError('Short solo disponible en Futures')
    px=rounded(ask*(1+direction*cfg['slippage_bps']/10000),spec['tick'],direction==1)
    fee=max(spec['fee'],0.0005) # conservative floor; disclosed assumption
    budget=min(cfg['budget'],equity*cfg['risk_pct']/100/(cfg['stop_pct']/100+2*fee+2*cfg['slippage_bps']/10000))
    qty=rounded(budget/(1+fee)/(px*spec['size']),spec['step'])
    nominal=qty*spec['size']*px
    if qty<spec['min_qty'] or nominal<spec['min_notional']: raise ValueError('Mínimo del mercado no cabe en presupuesto/riesgo')
    if qty>spec['max_qty'] or nominal>spec['max_notional']: raise ValueError('Máximo del mercado excedido')
    lev=1 if market=='spot' else cfg['leverage']
    if lev>spec['max_leverage']: raise ValueError('Apalancamiento supera especificaciones')
    return dict(direction=direction,qty=qty,units=qty*spec['size'],price=px,nominal=nominal,fee=nominal*fee,fee_rate=fee,margin=nominal/lev,leverage=lev,tick=spec['tick'])
