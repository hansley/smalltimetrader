from datetime import timedelta
from random import Random
from math import exp
from .sources import MACRO, NEWS_QUERIES


def demo_inputs(coins,now):
    end=now.replace(hour=0,minute=0,second=0,microsecond=0)
    markets={}
    for i,c in enumerate(coins):
        r=Random(2026+i); p=100; candles=[]
        for j in range(290):
            p*=exp(.0007*(-1 if i%2 else 1)+r.gauss(0,.015))
            candles.append((int((end-timedelta(days=290-j)).timestamp()),p))
        markets[c]={'primary':{'source':'synthetic','quote':'DEMO','candles':candles},'secondary_source':'synthetic','secondary_error':None,'gap':.001}
    macro={k:{'source':'synthetic','observation_date':end.date().isoformat(),'value':100 if k!='vix' else 20,'previous':100 if k!='vix' else 20,'change':0,'stale':False} for k in MACRO}
    news={k:[{'title':'Synthetic neutral headline','url':'https://example.invalid/demo','domain':'example.invalid','seen_at':now.isoformat(),'category':k}] for k in NEWS_QUERIES}
    return {'macro':macro,'news':news,'errors':{},'mode':'synthetic'},markets
