# SOP-EXP-2027-01: Seasonal Holdout Power & Human-in-the-Loop Governance

**Owner:** Aurora Holidays Experimentation & Decisioning Platform  
**Effective Season:** Winter Sun & Summer Early-Bird Trading Waves

## 1. The 8-Week Seasonal Power Window Mandate
Package holiday booking conversion rates average **0.45% to 1.35%** per weekly user cohort. Under a naive **1-in-10 (10%) solo user holdout**, detecting a **6% relative lift** at **80% statistical power** ($\alpha = 0.05$, two-sided) requires **36 to 98+ weeks**—exceeding an entire holiday trading season.

**Mandatory Threshold:** Every holdout experiment MUST reach **>= 80% statistical power within <= 8.0 weeks** (`Seasonal Power Window`).

## 2. Approved Power Acceleration Leverages
When `naive_10pct_holdout_weeks > 8.0`, the Decisioning Agent must traverse `planning_graph` and select one of:
1. **Graph Cluster Pooling + CUPED (`30%` split):** Pool structurally homogeneous campaigns sharing corridor and orbit tier (`CLUST-MED-DISCOVERY-SOC`), using `TabFM` pre-treatment propensity scores as a CUPED covariate (~32% variance reduction, reading in **4.8 weeks**).
2. **Pulse Switchback Holdout (`40%` checkout voucher suppression):** High-contrast time/session switchback across pooled voucher affiliates (`CLUST-AFF-VOUCHER-DACH`, reading in **3.5 weeks**).
3. **Matched-Market Regional Geo-Lift:** Pair regional postal/state markets (`CLUST-DACH-SEARCH-GENERIC`, reading in **5.2 weeks**).
4. **DV360 / YouTube Conversion Lift with Composite Deposit Funnel:** Combine confirmed bookings with EUR 99 Low-Deposit Locks (`CLUST-CANARIES-DV360-LIFT`, reading in **4.2 weeks**).

## 3. Human-in-the-Loop Budget Governance (`EUR 25,000` Gate)
- **Threshold:** Any single or cumulative campaign budget reallocation with `ABS(proposed_budget_delta_eur) >= 25000` MUST be logged in `decision_log` with `approval_status = 'PENDING_HUMAN_APPROVAL'` and explicitly signed off by a Trading Lead before execution.
