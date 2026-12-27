"""Specialist collectors, risk baseline, validation and supervisor agents."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from math import exp
from statistics import mean
import re, time
from .sources import market, MACRO, macro_series, NEWS_QUERIES, headlines
from .models import ensemble
from .risk import benchmark_agent


def parallel(jobs, workers=4):
    results={}; errors={}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(fn,*args):key for key,(fn,args) in jobs.items()}
        for future in as_completed(futures):
            key=futures[future]
            try: results[key]=future.result()
            except Exception as exc: errors[key]=str(exc)
    return results,errors


def context_agent(now):
    macro,errors=parallel({k:(macro_series,(k,v,now)) for k,v in MACRO.items()})
    news={}; news_errors={}
    # Separate queries for regions and policy/cryptography; avoid burst requests.
    for k,q in NEWS_QUERIES.items():
        try: news[k]=headlines(k,q,now)
        except Exception as exc: news_errors[k]=str(exc)
        time.sleep(5)
    return {'macro':macro,'news':news,'errors':{'macro':errors,'news':news_errors},'mode':'live'}


def baseline_agent(context):
    """Conservative risk overlay, not a learned causal market-direction model."""
    macro=context['macro']; news=context['news']; factors=[]
    fresh={k:v for k,v in macro.items() if not v.get('stale',True)}
    for k in ('brent','wti','usd','sp500','vix','fed_funds','unemployment','cpi','real_gdp','treasury_10y'):
        if k not in fresh: continue
        v=fresh[k]; prev=v['previous']; change=v['change']
        pct=change/abs(prev) if prev else 0
        # Transparent monitoring thresholds, not investment rules.
        flag=(k in ('brent','wti') and abs(pct)>.03) or (k=='usd' and abs(pct)>.01) or (k=='sp500' and abs(pct)>.02) or (k=='vix' and (v['value']>=25 or abs(pct)>.10)) or (k in ('fed_funds','treasury_10y','unemployment') and abs(change)>=.25) or (k=='cpi' and abs(pct)>.004) or (k=='real_gdp' and abs(pct)>.01)
        if flag: factors.append({'category':k,'kind':'macro_threshold','observation':v,'meaning':'material recent movement or elevated volatility; direction not assumed'})
    # News is a triage queue, not verified war status or a demonstrated cryptographic break.
    pattern=re.compile(r'\b(escalat\w*|sanctions?|ban(?:ned)?|exploit\w*|vulnerabilit\w*|breach\w*|attack\w*|ceasefire|breakthrough)\b',re.I)
    for category,articles in news.items():
        matches=[a for a in articles if pattern.search(a['title'])]
        domains={a['domain'] for a in matches if a.get('domain')}
        if len(domains)>=2:
            factors.append({'category':category,'kind':'unverified_news_attention','evidence':matches[:3],'meaning':'multiple domains report relevant keywords; confirm independently'})
    coverage=(len(fresh)+sum(bool(v) for v in news.values()))/(len(MACRO)+len(NEWS_QUERIES))
    severity=min(.65,.08*len(factors))
    return {'coverage':coverage,'risk':severity,'regime':'UNKNOWN' if coverage<.6 else 'ELEVATED' if severity>=.24 else 'NORMAL','factors':factors,'missing_macro':sorted(set(MACRO)-set(fresh)),'missing_or_empty_news':sorted(k for k in NEWS_QUERIES if not news.get(k)),'interpretation':'risk attenuation only; headline coverage and thresholds are not proof or directional causal estimates'}


def decision_agent(forecast,baseline,market_gap=None):
    fractions=forecast['scenario_fractions']; leader=max(fractions,key=fractions.get)
    # Risk, sparse context, and cross-exchange disagreement pull score toward neutral.
    quality=baseline['coverage']*(1-baseline['risk'])
    if market_gap is None: quality*=.8
    elif market_gap>.02: quality*=.4
    score=(fractions['UP']-fractions['DOWN'])*quality
    v=forecast['validation']; reason=[]
    if v['holdout_origins']<10: reason.append('limited holdout observations')
    if v['ensemble_mae_log_return']>=v['no_change_mae_log_return']: reason.append('ensemble did not beat no-change MAE')
    if baseline['coverage']<.6: reason.append('incomplete global context')
    if market_gap is not None and market_gap>.02: reason.append('cross-exchange quote discrepancy')
    if market_gap is None: reason.append('no independent exchange cross-check')
    if leader=='FLAT' or abs(score)<.15: reason.append('weak directional evidence')
    label='UNCERTAIN' if reason else ('UP' if score>0 else 'DOWN')
    return {'direction':label,'market_only_direction':leader,'direction_score':score,'abstention_reasons':reason,'score_type':'uncalibrated scenario score, not probability or trading instruction'}


def market_agent(symbol,now,primary):
    a=market(symbol,now,primary)
    secondary='binance' if primary=='coinbase' else 'coinbase'
    b=None; error=None; gap=None
    try:
        b=market(symbol,now,secondary)
        if b['candles'][-1][0]==a['candles'][-1][0]: gap=abs(a['candles'][-1][1]/b['candles'][-1][1]-1)
    except Exception as exc: error=str(exc)
    return {'primary':a,'secondary_source':b['source'] if b else None,'secondary_error':error,'gap':gap,'gap_note':'USD versus USDT, includes basis; no currency conversion'}


def supervisor(coins,horizons,now,primary='coinbase',demo=False,benchmark='BTC',risk_windows=(30,90,180),annual_risk_free_pct=0.0):
    requested=list(coins)
    universe=list(dict.fromkeys([*requested,benchmark]))
    if demo:
        from .demo import demo_inputs
        context,markets=demo_inputs(universe,now); errors={}
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            context_future=pool.submit(context_agent,now)
            markets,errors=parallel({c:(market_agent,(c,now,primary)) for c in universe})
            context=context_future.result()
    baseline=baseline_agent(context); reports={}
    benchmark_market=markets.get(benchmark)
    ref_candles=benchmark_market['primary']['candles'] if benchmark_market else []
    for coin,m in markets.items():
        if coin not in requested: continue
        candles=m['primary']['candles']; prices=[p for t,p in candles]
        result={'price':prices[-1],'price_candle_open_utc':datetime.fromtimestamp(candles[-1][0],timezone.utc).isoformat(),'source':m['primary']['source'],'quote':m['primary']['quote'],'input_candles':candles,'cross_check':{k:v for k,v in m.items() if k!='primary'},'forecasts':{}}
        result['benchmark_metrics']=benchmark_agent(candles,ref_candles,risk_windows,annual_risk_free_pct)
        for h in horizons:
            try:
                f=ensemble(prices,h); result['forecasts'][str(h)]={**f,**decision_agent(f,baseline,m['gap'])}
            except ValueError as exc: result['forecasts'][str(h)]={'direction':'UNCERTAIN','error':str(exc)}
        reports[coin]=result
    return {'as_of':now.isoformat(),'mode':'SYNTHETIC_DEMO' if demo else 'LIVE_RESEARCH','baseline':baseline,'context':context,'assets':reports,'asset_errors':{c:e for c,e in errors.items() if c in requested},'benchmark':{'symbol':benchmark,'source':benchmark_market['primary']['source'] if benchmark_market else None,'quote':benchmark_market['primary']['quote'] if benchmark_market else None,'input_candles':ref_candles,'risk_windows_days':list(risk_windows),'annual_risk_free_pct':annual_risk_free_pct,'error':errors.get(benchmark)},'horizon_unit':'days','disclaimer':'Research only. No trading or calibrated profit expectation.'}
