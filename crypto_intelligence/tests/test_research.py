import unittest
from datetime import datetime,timezone
from math import exp
from unittest.mock import patch
from crypto_intelligence.models import ensemble, MODELS
from crypto_intelligence.agents import supervisor, baseline_agent, decision_agent
from crypto_intelligence.sources import market

class ResearchTests(unittest.TestCase):
    def test_ensemble(self):
        f=ensemble([100*exp(i*.001) for i in range(290)],7)
        self.assertEqual(set(f['models']),set(MODELS))
        self.assertAlmostEqual(sum(v['weight'] for v in f['models'].values()),1)
        self.assertAlmostEqual(sum(f['scenario_fractions'].values()),1)
        self.assertGreater(f['expected_return_pct'],0)
        self.assertGreater(f['validation']['holdout_origins'],10)
    def test_bad_prices(self):
        with self.assertRaises(ValueError): ensemble([0]*290,7)
    def test_flat_baseline(self):
        f=ensemble([100]*290,7)
        d=decision_agent(f,{'coverage':1,'risk':0},0)
        self.assertEqual(d['direction'],'UNCERTAIN')
    def test_missing_context(self):
        b=baseline_agent({'macro':{},'news':{}})
        self.assertEqual(b['regime'],'UNKNOWN'); self.assertEqual(b['coverage'],0)
    def test_demo_multi_asset(self):
        args=(['BTC','ETH'],[1,7,30],datetime(2026,12,27,tzinfo=timezone.utc))
        a=supervisor(*args,demo=True); b=supervisor(*args,demo=True)
        self.assertEqual(a,b); self.assertEqual(a['mode'],'SYNTHETIC_DEMO')
        self.assertEqual(set(a['assets']),{'BTC','ETH'})
        self.assertEqual(set(a['assets']['BTC']['forecasts']),{'1','7','30'})
    def test_market_excludes_incomplete_and_gaps(self):
        import json
        now=datetime(2026,12,27,12,tzinfo=timezone.utc); end=int(now.replace(hour=0).timestamp())
        rows=[[end-86400*i,1,2,1,2,1] for i in range(150)]
        with patch('crypto_intelligence.sources.get',return_value=json.dumps(rows)):
            m=market('BTC',now); self.assertEqual(m['candles'][-1][0],end-86400)
        rows=[r for r in rows if r[0]!=end-86400*3]
        with patch('crypto_intelligence.sources.get',return_value=json.dumps(rows)):
            with self.assertRaises(ValueError): market('BTC',now)

if __name__=='__main__': unittest.main()
