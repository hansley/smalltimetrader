# Crypto Intelligence — agentic research architecture

An isolated, read-only Python 3.10+ module for SmallTimeTrader. It predicts directional scenarios for a configurable set of assets. It does not import the trading engine, use exchange credentials, submit orders or send alerts. No dependency installation is necessary.

## Run

From repository root:

```bash
# Fully offline, deterministic, synthetic results
python -m crypto_intelligence --demo --limit 3
# Live public sources, 10 configured tickers, daily forecast horizons
python -m crypto_intelligence
# Select X assets from a manually configured universe
python -m crypto_intelligence --coins BTC,ETH,SOL,XRP,LINK --limit 5 --horizons 1,7,30
# Run focused tests
python -m unittest discover -s crypto_intelligence/tests -v
```

Configure 1–100 tickers (default 10), select Coinbase USD or Binance USDT as the primary exchange, and set horizons in integer days (1–30). Symbols are exchange tickers, not market-cap ranks; listings and availability vary. No automatic asset discovery is implied. Use distinct output paths for demo and live runs with `--db` and `--output`. Each run creates a JSON research report and appends an immutable snapshot to SQLite (input candles, news provenance, macro observations, model output, failure details). Run via an external scheduler only after validating live endpoints and rate budgets. Daily closed candles mean intraday changes are not yet forecast.

## Agent topology

```mermaid
flowchart TD
    S[Supervisor: asset universe, horizons] --> M[Exchange data agents]
    S --> X[Global context coordinator]
    M --> Q[Data quality and cross-check]
    X --> O[US economy and oil]
    X --> G[Regional conflict news]
    X --> R[Crypto and AI regulation]
    X --> A[AI news and cryptographic security]
    Q --> F[Forecasting ensemble per asset and horizon]
    F --> V[Chronological validation and weighting]
    O --> B[International risk baseline]
    G --> B
    R --> B
    A --> B
    V --> D[Decision and abstention agent]
    B --> D
    D --> L[JSON and SQLite audit log]
```

| Specialist | Implementation |
|---|---|
| Market data | Coinbase daily USD candles, Binance USDT independent check; primary can be swapped. Reject gaps, stale histories, invalid prices and incomplete daily candles. No assumption that USDT always exactly equals USD. |
| Statistical | 30-day drift; exponential moving average of returns; AR(1) recursively forecast; log-price mean reversion. |
| Machine learning | Direct horizon-specific ridge regression on lagged return and volatility features. |
| Benchmark | No-change (random-walk point forecast). |
| Validation | Rolling-origin, non-overlapping target windows; first half weights methods by inverse MAE, second half evaluates fixed ensemble against baseline. Report directional accuracy and sample sizes. |
| US and energy | FRED Brent, WTI, fed funds, CPI, unemployment, real GDP, broad USD, S&P 500, VIX and 10-year Treasury. Report observation date, prior reading, age, change and source. |
| Regional conflicts | GDELT discovery queues for Eastern Europe, Middle East and selected African and Asian regions. Report recent headline evidence and source URLs; flag possible escalation or de-escalation for review. |
| Regulation | Separate crypto and AI policy searches across jurisdictions; discovery, not legal interpretation. |
| AI and security | AI research/industry news and cryptographic security/quantum/AI vulnerability search; headlines are unverified, never proof of a broken signature algorithm. |
| Risk baseline | Threshold-based macro and multi-domain headline attention flags, source completeness and freshness. A shared risk regime attenuates the directional score rather than assuming oil increases or war always cause crypto declines. |
| Decision | UP, DOWN or UNCERTAIN; expected market-only return, historical residual interval, empirical UP/DOWN/FLAT fractions, risk-adjusted signed score, model weights, reasons for abstaining. |

These are bounded, deterministic specialist agents coordinated concurrently; not an autonomous LLM swarm. No external news text is executed or treated as a prompt. The report preserves uncertainty separately from the forecast. The development baseline is shared across assets; it is not trained as a causal direction model. News is a discovery queue, not comprehensive conflict status or a verified vulnerability feed.

### Sources

- Coinbase Exchange candles: https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles
- Binance market data: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints
- FRED series: https://fred.stlouisfed.org/ (for example https://fred.stlouisfed.org/series/DCOILBRENTEU and https://fred.stlouisfed.org/series/CPIAUCSL)
- GDELT DOC API: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
- For escalation and corroboration: official regulators (SEC, CFTC, ESMA, FCA); central banks; UN/OCHA and other authoritative conflict assessments; NIST PQC https://www.nist.gov/pqc and protocol-specific security advisories. These direct corroboration adapters are future work, not currently implemented.

### Prediction contract

Horizon-specific expected return is an ensemble estimate, not a guarantee. Residual-derived fractions are empirical scenarios, not calibrated probabilities. FLAT is within approximately ±0.5% (log-symmetric threshold). The risk-adjusted score is (UP fraction − DOWN fraction) × data coverage × (1 − risk), with additional disagreement penalties. A score below 0.15 in absolute value, less than 10 holdout observations, benchmark underperformance, missing cross-check or inadequate context yields UNCERTAIN. Long horizons may often abstain because a roughly 290-day sample is intentionally limited.

Macro CSV values are latest available revised observations, not point-in-time vintages; do not use them to claim historical macro performance. The macro overlay does **not** change the expected market-only return estimate. A headline attention flag reflects keyword matches across publisher domains, not independent verification (syndication is possible). Risk thresholds and weights are heuristic. Prices and news data may be limited by upstream access, API policies, missing assets, and revisions.

## Next steps before production

1. Verify live API connectors and source coverage, respect provider terms and rate limits; use persistent cache and throttling.
2. Store source publication and availability times, raw payload hashes, ALFRED vintages and exchange OHLCV history over multiple years.
3. Add direct official policy/event adapters, dedup syndicated news, evidence verification and separate event severity, relevance and confidence. Maintain per-asset cryptography inventory (signature/hash algorithms, upgrade governance, known advisories, PQC plans). Distinguish AI-assisted exploits from cryptanalysis and credible quantum risk.
4. Learn macro and asset-specific event impacts on strictly point-in-time features via nested walk-forward tests. Compare price-only vs price+context, check calibration (Brier/log loss), drift and regime-specific performance. Add gradient boosting and ARIMA/GARCH challengers; promote only after out-of-sample improvement.
5. Optionally add schema-constrained LLM extraction behind a provider-neutral gateway (e.g. Bedrock), with evidence citations and human review; no order permissions. Add dashboard, monitoring, and scheduled jobs.
6. Test in shadow mode across assets and regimes. No automatic execution is authorised by this module.

## Tests

Focused tests exercise chronological ensemble outputs, benchmark abstention, invalid inputs, missing baseline context, deterministic multi-asset demo, incomplete candle exclusion and contiguous market history. Live data connections must be smoke-tested in a deployment environment with internet access; the offline tests mock market responses and do not verify source uptime.

## Benchmark alpha and beta

The benchmark agent measures each asset's historical excess-return regression against Bitcoin (default), with 30-, 90- and 180-day matched daily windows. It retrieves the benchmark separately if it is outside the asset universe. All returns are computed from aligned, contiguous closed candles on the primary exchange. The daily intercept is alpha; beta measures sensitivity to the benchmark; correlation and R² describe how much of the historical variation is associated with that benchmark. Annualised alpha is the arithmetic daily intercept ×365, not a compound forecast. The annual risk-free rate defaults to zero (a benchmark-relative intercept, not a full CAPM estimate); a user can supply another rate. Missing/constant benchmark data produces unavailable metrics, not a default zero. These statistics are output alongside forecasts, not used to alter forecast direction or execute trades.

```bash
python -m crypto_intelligence --exchange binance --benchmark BTC --risk-windows 30,90,180
python -m crypto_intelligence --coins SOL,LINK --benchmark ETH --risk-free-rate 3.5
```
