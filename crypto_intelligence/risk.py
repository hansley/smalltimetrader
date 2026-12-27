"""Historical benchmark-relative risk and performance metrics."""

from math import isfinite, sqrt
from statistics import mean

DAY = 86400


def _daily_returns(candles):
    prices = {int(t): float(p) for t, p in candles if isfinite(p) and p > 0}
    return {t: p / prices[t-DAY] - 1 for t, p in prices.items() if t-DAY in prices}


def alpha_beta(asset_candles, benchmark_candles, window=90, annual_risk_free_pct=0.0):
    """OLS daily excess returns versus matched benchmark returns, no forward data.

    Alpha is the fitted intercept, annualised arithmetically (365 × daily).
    Beta is the OLS slope. Neither is a forecast or a recommendation.
    """
    if window < 20 or not isfinite(annual_risk_free_pct) or annual_risk_free_pct <= -100:
        raise ValueError("window must be >=20 and annual risk-free rate must exceed -100%")
    asset = _daily_returns(asset_candles)
    benchmark = _daily_returns(benchmark_candles)
    if not asset or not benchmark:
        raise ValueError("missing aligned daily returns")
    end = min(max(asset), max(benchmark))
    times = list(range(end-(window-1)*DAY, end+DAY, DAY))
    if any(t not in asset or t not in benchmark for t in times):
        raise ValueError("insufficient contiguous matched daily returns for requested window")
    rf = (1+annual_risk_free_pct/100)**(1/365)-1
    x = [benchmark[t]-rf for t in times]
    y = [asset[t]-rf for t in times]
    mx, my = mean(x), mean(y)
    xx = sum((v-mx)**2 for v in x)
    yy = sum((v-my)**2 for v in y)
    xy = sum((a-mx)*(b-my) for a,b in zip(x,y))
    if xx <= 1e-15:
        raise ValueError("benchmark return variance too small for beta")
    beta = xy/xx
    alpha = my-beta*mx
    correlation = max(-1.0, min(1.0, xy/sqrt(xx*yy))) if yy > 1e-15 else None
    return {
        "observations":len(times), "window_days":window, "last_candle_timestamp":end,
        "alpha_daily_pct":alpha*100, "alpha_annualised_pct":alpha*365*100,
        "beta":beta, "correlation":correlation,
        "r_squared":correlation**2 if correlation is not None else None,
        "annual_risk_free_pct":annual_risk_free_pct,
        "method":"OLS daily excess simple returns; arithmetic annualisation; historical only"
    }


def benchmark_agent(asset_candles, benchmark_candles, windows=(30,90,180), annual_risk_free_pct=0.0):
    result={}
    for w in windows:
        try:
            result[str(w)]=alpha_beta(asset_candles,benchmark_candles,w,annual_risk_free_pct)
        except ValueError as e:
            result[str(w)]={"error":str(e)}
    return result
