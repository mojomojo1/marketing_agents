# SOP-FCST-2027-03: Weather-Covariate Demand Baselines with TimesFM 3.0

**Owner:** Aurora Holidays Demand Forecasting & Causal AI Team

## 1. Why Weather Confounds Observational Attribution
Origin-market cold fronts and heavy rainfall (`northern_eu_rain_mm >= 12 mm/day`) in Germany, the UK, the Netherlands, and the Nordics drive **+18% to +34% organic sun-corridor booking spikes** within 48 hours. Unadjusted attribution models mistakenly credit lower-funnel paid search and affiliate partners for these weather-driven organic surges.

## 2. Standard BigQuery `AI.FORECAST` (`TimesFM 3.0`) Specification
All corridor baselines use `TimesFM 3.0` with:
- `PAST_COVARIATE_COLS => ['organic_app_searches']`
- `FUTURE_COVARIATE_COLS => ['northern_eu_rain_mm', 'origin_temp_anomaly_c', 'is_weekend_int', 'is_school_holiday_int']` (strictly numeric `INT64`/`FLOAT64`).
- **Threshold:** Require paid media lift to exceed the `TimesFM 3.0` 95% upper prediction interval or randomized holdout control before logging positive incremental lift.
