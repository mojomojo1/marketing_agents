# SOP-AUDIT-2026-Q3: OmniMTA Attribution vs. Causal Incrementality Deep-Dive

**Owner:** Aurora Holidays Marketing Science & Econometrics Guild  
**Scope:** Package Holiday & Charter Flight Media Across DE, UK, NL, and Nordics

## 1. Executive Finding
Our Q3 partner incrementality experiment (`CMP-AFF-DE-BALEARICS-01`) revealed a **3.6x divergence** between observational attribution and causal lift:
- **OmniMTA Attributed ROAS (`aROAS`)**: `4.82x` (EUR 2.02M attributed booking revenue on EUR 420k spend).
- **BQML Campaign Marginal ROAS (`mROAS`)**: `3.95x` (observational diminishing-returns curve).
- **Holdout-Verified Incremental ROAS (`iROAS`)**: `1.34x` (`calibration_lambda = 0.278`).

## 2. Root Cause: The "Customer Orbit" Cannibalization Effect
Cross-lakehouse auditing joining **GA4**, **Adobe Analytics App/Web sessions**, and **Snowflake CRM loyalty profiles** proved that **68.4%** of converters credited to checkout voucher affiliates were already active inside **Aurora's 14-Day Customer Orbit** (`>= 3 MyAurora mobile app opens`, `>= 1 saved resort shortlist`, or `>= 2 historical package bookings`). Over **24%** of checkout sessions exhibited voucher-code exit intent immediately before payment.

## 3. Mandatory Calibration Policy
- **Rule:** Never scale lower-funnel affiliate or navigational brand-search budgets using uncalibrated `omnimta_attributed_roas` or uncalibrated `bqml_marginal_roas`.
- **Action:** Every campaign with `in_orbit_converter_share > 0.50` and `calibration_status = 'UNCALIBRATED'` must undergo a Switchback or Matched-Market Geo-Lift holdout, writing its measured `calibration_lambda = proven_incremental_roas / omnimta_attributed_roas` back into daily bidding feeds.
