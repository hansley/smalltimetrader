import unittest
from crypto_intelligence.risk import alpha_beta, benchmark_agent

def candles(returns):
    result=[(0,100.0)]
    for i,r in enumerate(returns,1):
        result.append((i*86400,result[-1][1]*(1+r)))
    return result

class RiskTests(unittest.TestCase):
    def test_known_alpha_beta(self):
        x=[.01,-.02,.03,-.01]*30
        b=candles(x); a=candles([.001+1.5*r for r in x])
        result=alpha_beta(a,b,90)
        self.assertAlmostEqual(result['beta'],1.5)
        self.assertAlmostEqual(result['alpha_daily_pct'],.1)
        self.assertAlmostEqual(result['r_squared'],1)
    def test_self_benchmark(self):
        a=candles([.01,-.02]*50)
        r=alpha_beta(a,a,90,3.5)
        self.assertAlmostEqual(r['beta'],1)
        self.assertAlmostEqual(r['alpha_daily_pct'],0)
    def test_gapped_series(self):
        a=candles([.01,-.02]*50)
        with self.assertRaises(ValueError):
            alpha_beta(a[:50]+a[51:],a,90)
    def test_zero_variance(self):
        a=candles([0]*100)
        self.assertIn('error',benchmark_agent(a,a,[90])['90'])
    def test_missing_benchmark(self):
        a=candles([.01,-.02]*50)
        self.assertIn('error',benchmark_agent(a,[],[90])['90'])

if __name__=='__main__': unittest.main()
