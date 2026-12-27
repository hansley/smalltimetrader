"""Pure-python forecasts and chronological validation; no external dependencies."""
from math import exp, log, sqrt, isfinite
from statistics import mean, stdev


def returns(prices):
    return [log(b/a) for a,b in zip(prices, prices[1:])]


def drift(p, h):
    return mean(returns(p)[-30:])*h


def ema(p, h):
    r = returns(p)[-60:]
    avg = r[0]
    for x in r[1:]:
        avg = .15*x + .85*avg
    return avg*h


def ar1(p, h):
    r = returns(p)[-90:]
    x,y = r[:-1],r[1:]
    mx,my = mean(x),mean(y)
    denom = sum((a-mx)**2 for a in x)
    beta = sum((a-mx)*(b-my) for a,b in zip(x,y))/denom if denom else 0
    beta = max(-.95,min(.95,beta))
    a = my-beta*mx
    z = r[-1]
    total = 0
    for _ in range(h):
        z = a+beta*z
        total += z
    return total


def reversion(p,h):
    levels = [log(x) for x in p[-30:]]
    return (mean(levels)-levels[-1])*(1-exp(-h/10))


def ridge(p,h):
    """Direct horizon regression using lagged returns and volatility, fit on past only."""
    r=returns(p)
    def features(i):
        a=r[i-10:i]
        return [1, sum(a[-3:]),sum(a), stdev(a)]
    rows=[(features(i),sum(r[i:i+h])) for i in range(10,len(r)-h+1)]
    a=[[sum(x[j]*x[k] for x,y in rows)+(0.01 if j==k and j else 0) for k in range(4)] + [sum(x[j]*y for x,y in rows)] for j in range(4)]
    for j in range(4):
        pivot=max(range(j,4),key=lambda i:abs(a[i][j]))
        a[j],a[pivot]=a[pivot],a[j]
        q=a[j][j]
        if abs(q)<1e-12: return drift(p,h)
        a[j]=[v/q for v in a[j]]
        for i in range(4):
            if i!=j:
                q=a[i][j]; a[i]=[v-q*w for v,w in zip(a[i],a[j])]
    return sum(c[-1]*x for c,x in zip(a,features(len(r))))


MODELS={'drift':drift,'ema_momentum':ema,'ar1':ar1,'mean_reversion':reversion,'ridge':ridge,'no_change':lambda p,h:0.0}


def quantile(x,q):
    s=sorted(x); i=q*(len(s)-1); j=int(i)
    return s[j]+(i-j)*(s[min(j+1,len(s)-1)]-s[j])


def ensemble(prices,h,flat=.005):
    if h not in range(1,31) or len(prices)<100+4*h or any(not isfinite(p) or p<=0 for p in prices):
        raise ValueError('Need positive finite prices, horizon 1..30 and at least 100+4*h candles')
    # Non-overlapping targets. Earlier half estimates weights; later half checks blend.
    origins=list(range(70,len(prices)-h,h))[-80:]
    split=len(origins)//2
    if split<3 or len(origins)-split<3: raise ValueError('Too few validation origins')
    actual=[log(prices[i+h]/prices[i]) for i in origins]
    preds={n:[f(prices[:i+1],h) for i in origins] for n,f in MODELS.items()}
    errors={n:mean(abs(a-b) for a,b in zip(actual[:split],v[:split])) for n,v in preds.items()}
    raw={n:1/max(e,1e-6) for n,e in errors.items()}; total=sum(raw.values())
    weights={n:v/total for n,v in raw.items()}
    combined=[sum(weights[n]*v[i] for n,v in preds.items()) for i in range(split,len(origins))]
    residual=[a-b for a,b in zip(actual[split:],combined)]
    forecasts={n:f(prices,h) for n,f in MODELS.items()}
    point=sum(weights[n]*v for n,v in forecasts.items())
    # Empirical historical residual scenarios; not a calibrated forward probability.
    scenarios=[point+e for e in residual]
    threshold=log(1+flat)
    counts={'UP':sum(x>threshold for x in scenarios),'DOWN':sum(x<-threshold for x in scenarios)}
    counts['FLAT']=len(scenarios)-sum(counts.values())
    fractions={k:v/len(scenarios) for k,v in counts.items()}
    return {'expected_return_pct':100*(exp(point)-1),'scenario_fractions':fractions,
            'return_interval_pct':[100*(exp(quantile(scenarios,q))-1) for q in (.1,.9)],
            'validation':{'weighting_origins':split,'holdout_origins':len(residual),'ensemble_mae_log_return':mean(abs(e) for e in residual),'no_change_mae_log_return':mean(abs(x) for x in actual[split:]),'direction_accuracy':mean((a>threshold)==(b>threshold) and (a<-threshold)==(b<-threshold) for a,b in zip(actual[split:],combined))},
            'models':{n:{'weight':weights[n],'forecast_pct':100*(exp(v)-1),'training_mae':errors[n]} for n,v in forecasts.items()}}
