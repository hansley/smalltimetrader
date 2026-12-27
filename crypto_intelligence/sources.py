"""Bounded public data fetchers. News text is untrusted data, never instructions."""
from datetime import datetime, timezone, timedelta
from urllib.request import urlopen, Request
from urllib.parse import urlencode
import csv, io, json, re, time
from math import isfinite

UTC=timezone.utc

def get(url, params=None):
    if params: url += '?' + urlencode(params)
    last=None
    for attempt in range(2):
        try:
            with urlopen(Request(url,headers={'User-Agent':'smalltimetrader-research/1.0'}),timeout=12) as r:
                b=r.read(2_000_001)
                if len(b)>2_000_000: raise ValueError('Response too large')
                return b.decode('utf-8')
        except Exception as e:
            last=e
            if attempt==0: time.sleep(1)
    raise RuntimeError(f'{type(last).__name__}: {last}')


def market(symbol, now, exchange='coinbase', days=290):
    if not re.fullmatch(r'[A-Z0-9]{2,12}',symbol): raise ValueError('Invalid ticker')
    end=now.replace(hour=0,minute=0,second=0,microsecond=0); start=end-timedelta(days=days)
    if exchange=='coinbase':
        url=f'https://api.exchange.coinbase.com/products/{symbol}-USD/candles'
        raw=json.loads(get(url,{'granularity':86400,'start':start.isoformat(),'end':end.isoformat()}))
        rows=[(int(x[0]),float(x[4])) for x in raw]
    elif exchange=='binance':
        url='https://api.binance.com/api/v3/klines'
        raw=json.loads(get(url,{'symbol':symbol+'USDT','interval':'1d','startTime':int(start.timestamp()*1000),'endTime':int(end.timestamp()*1000)-1,'limit':days}))
        rows=[(int(x[0])//1000,float(x[4])) for x in raw]
    else: raise ValueError('Unsupported exchange')
    by_time={t:p for t,p in rows if start.timestamp()<=t<end.timestamp() and isfinite(p) and p>0}
    # Do not bridge absent observations or use unfinished candles.
    series=[]; t=int(end.timestamp())-86400
    while t in by_time:
        series.append((t,by_time[t])); t-=86400
    if len(series)<128: raise ValueError('Insufficient fresh contiguous daily candles')
    return {'source':url,'quote':'USD' if exchange=='coinbase' else 'USDT','candles':list(reversed(series))}


MACRO={'brent':'DCOILBRENTEU','wti':'DCOILWTICO','fed_funds':'FEDFUNDS','cpi':'CPIAUCSL','unemployment':'UNRATE','real_gdp':'GDPC1','usd':'DTWEXBGS','vix':'VIXCLS','sp500':'SP500','treasury_10y':'DGS10'}

def macro_series(name, code, now):
    url='https://fred.stlouisfed.org/graph/fredgraph.csv'
    raw=get(url,{'id':code,'cosd':(now-timedelta(days=800)).date().isoformat()})
    items=[]
    for row in csv.DictReader(io.StringIO(raw)):
        try:
            d=datetime.fromisoformat(row.get('observation_date') or row.get('DATE')).replace(tzinfo=UTC)
            v=float(row[code]);
            if d<=now and isfinite(v): items.append((d,v))
        except (ValueError,TypeError,KeyError): continue
    if len(items)<2: raise ValueError('Insufficient observations')
    items.sort(); d,v=items[-1]; prev=items[-2][1]
    max_age=150 if name=='real_gdp' else 65 if name in ('fed_funds','cpi','unemployment') else 10
    age=(now-d).days
    return {'source':f'https://fred.stlouisfed.org/series/{code}','observation_date':d.date().isoformat(),'value':v,'previous':prev,'change':v-prev,'age_days':age,'stale':age>max_age,'vintage':'latest revised; not for historical backtests'}


NEWS_QUERIES={
 'war_europe':'(Ukraine OR Russia) (war OR ceasefire OR sanctions)',
 'war_middle_east':'(Iran OR Israel OR Gaza OR Yemen) (war OR ceasefire OR sanctions)',
 'war_africa_asia':'(Sudan OR Congo OR Taiwan OR Myanmar) (conflict OR war OR ceasefire)',
 'crypto_regulation':'(cryptocurrency OR bitcoin OR stablecoin) (regulation OR ban OR legislation OR SEC OR MiCA)',
 'ai_policy':'("artificial intelligence" OR "AI model") (regulation OR legislation OR policy)',
 'ai_news':'("artificial intelligence" OR "AI model") (research OR breakthrough OR investment OR security)',
 'crypto_security':'(cryptography OR blockchain OR bitcoin) (quantum OR vulnerability OR exploit OR "artificial intelligence")',
}

def headlines(category, query, now):
    url='https://api.gdeltproject.org/api/v2/doc/doc'
    raw=json.loads(get(url,{'query':query+' sourcelang:english','mode':'artlist','format':'json','maxrecords':15,'timespan':'3d','sort':'datedesc'}))
    records=[]; seen=set()
    for a in raw.get('articles',[]):
        link=a.get('url',''); title=a.get('title','')[:400]
        if not link.startswith(('https://','http://')) or not title or link in seen: continue
        try: d=datetime.strptime(a['seendate'],'%Y%m%dT%H%M%SZ').replace(tzinfo=UTC)
        except (ValueError,KeyError): continue
        if not now-timedelta(days=3)<=d<=now: continue
        seen.add(link); records.append({'category':category,'title':title,'url':link,'seen_at':d.isoformat(),'domain':a.get('domain','')})
    return records
