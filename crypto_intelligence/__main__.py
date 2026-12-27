import argparse,json,sqlite3,re
from datetime import datetime,timezone
from pathlib import Path
from .agents import supervisor

DEFAULT=['BTC','ETH','SOL','XRP','ADA','DOGE','AVAX','LINK','DOT','LTC']

def main():
    p=argparse.ArgumentParser(description='Read-only multi-agent crypto forecasting')
    p.add_argument('--coins',default=','.join(DEFAULT),help='Comma-separated ticker universe')
    p.add_argument('--limit',type=int,help='Analyse first N configured tickers')
    p.add_argument('--horizons',default='1,7,30',help='Days (1..30)')
    p.add_argument('--exchange',choices=['coinbase','binance'],default='coinbase')
    p.add_argument('--demo',action='store_true',help='Offline synthetic data only')
    p.add_argument('--db',default='crypto_intelligence.sqlite')
    p.add_argument('--output',default='crypto_intelligence_report.json')
    a=p.parse_args()
    coins=list(dict.fromkeys(x.strip().upper() for x in a.coins.split(',') if x.strip()))
    if not coins or any(not re.fullmatch(r'[A-Z0-9]{2,12}',c) for c in coins) or len(coins)>100: p.error('Provide 1..100 valid distinct tickers')
    if a.limit is not None:
        if not 1<=a.limit<=len(coins): p.error('limit must fit configured universe')
        coins=coins[:a.limit]
    try: horizons=sorted(set(map(int,a.horizons.split(','))))
    except ValueError: p.error('Invalid horizons')
    if not horizons or any(not 1<=h<=30 for h in horizons): p.error('horizons must be 1..30 days')
    now=datetime.now(timezone.utc)
    report=supervisor(coins,horizons,now,a.exchange,a.demo)
    data=json.dumps(report,indent=2,allow_nan=False)
    Path(a.output).write_text(data+'\n',encoding='utf-8')
    with sqlite3.connect(a.db) as con:
        con.execute('CREATE TABLE IF NOT EXISTS intelligence_runs (id INTEGER PRIMARY KEY, as_of TEXT NOT NULL, mode TEXT NOT NULL, report TEXT NOT NULL)')
        con.execute('INSERT INTO intelligence_runs(as_of,mode,report) VALUES(?,?,?)',(report['as_of'],report['mode'],data))
    print(f"{report['mode']}: {len(report['assets'])}/{len(coins)} assets | regime {report['baseline']['regime']} | report {a.output}")
    for coin,asset in report['assets'].items():
        print(coin,', '.join(f"{h}d {f['direction']}" for h,f in asset['forecasts'].items()))
    for coin,error in report['asset_errors'].items(): print(f'{coin}: unavailable ({error})')
    return 0 if report['assets'] else 2

if __name__=='__main__': raise SystemExit(main())
