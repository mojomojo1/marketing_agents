# Architecture & Interactive Walkthrough Guide

This guide walks through each layer of the **Marketing Incrementality & Agentic Decisioning Blueprint** after running `make all`.

---

## 1. Borderless Lakehouse & Unstructured Playbooks (`sql/01_lakehouse_models_and_graphs.sql`)

1. Open **Cloud Storage** (`gs://<PROJECT_ID>-marketing-lakehouse`) to inspect:
   - `borderless_lakehouse/adobe_sessions/sessions.jsonl`
   - `borderless_lakehouse/snowflake_crm_profiles/profiles.jsonl`
   - `unstructured_docs/*.md` (4 governance & experimentation SOPs)
2. In **BigQuery Studio**, run **Demo 1** and **Demo 2** in `sql/01_lakehouse_models_and_graphs.sql` to see:
   - Zero-copy Customer Orbit overlap (`~65%–75%` pre-click orbit share on Voucher Affiliates & Brand Search vs. `<17%` on DV360 & Paid Social Discovery).
   - Structured governance thresholds extracted from Markdown SOPs via `AI.GENERATE`.

---

## 2. Knowledge Catalog, AI Enrichment & Steward Change Requests

1. **Business Glossary**: Open **Dataplex → Glossaries → `Marketing Attribution & Causal Incrementality Glossary`** to inspect the 6 canonical terms (`OmniMTA aROAS`, `Incremental ROAS (iROAS)`, `Campaign Marginal ROAS (mROAS)`, `In-Orbit Converter`, `Calibration Lambda`, `Seasonal Power Window`).
2. **AI Enrichment & Steward Approval Queue**:
   - Open **Dataplex → Change requests** (filter location to `us`) to review and approve the staged SOP-grounded column definitions on `raw_partner_mta_feed`.
   - Open `raw_partner_mta_feed` in **BigQuery Studio → Insights / Schema** (or **Dataplex → Govern** in your scan region) to inspect Gemini-generated table/column documentation (`partner-feed-ai-doc-enrichment`) and statistical column profiles (`partner-feed-profile-enrichment`).

---

## 3. Enterprise Ontology (`SUBCLASS_OF`) & End-to-End Data Lineage

1. **Ontology Reasoning**: Run **Demo 6** in `sql/01_lakehouse_models_and_graphs.sql`. Variable-length ISO GQL path traversal (`-[:SUBCLASS_OF]->{0,3}`) propagates `Orbit Cannibalization Guardrail` from superclass `LowerFunnelDemandCapture` down to leaf `AffiliateVoucherIntervention` campaigns and flags `DEST-RVN` (`Lapland`, `93%` charter load factor) via `CapacityConstrainedCharter`.
2. **Visual Lineage**: Click `marketing_incrementality_hub.decision_log` in BigQuery Explorer → **Lineage** tab to trace upstream provenance back to Snowflake CRM, Adobe S3, GCS SOPs, `TimesFM 3.0`, and `TabFM`, plus downstream activation into `omnimta_engine.calibrated_lambda_priors` and `google_ads_dv360.emea_value_bidding_feed`.

---

## 4. Visual BigQuery Property Graphs (`sql/02_bigquery_graph_visual_queries.sql`)

1. Run **Visualization 1 (`customer_orbit_graph`)**, **Visualization 2 (`planning_graph`)**, or **Visualization 3 (`enterprise_ontology_graph`)** from `sql/02_bigquery_graph_visual_queries.sql`.
2. In the BigQuery Query Results pane, switch from **Table** to **Graph** to explore the interactive network topology (`TO_JSON` path rendering).

---

## 5. Foundation Models & Power Lab (`notebooks/marketing_incrementality_modeling_lab.ipynb`)

Import `notebooks/marketing_incrementality_modeling_lab.ipynb` into **BigQuery Studio (Colab Enterprise)** and run all cells to visualize:
- Observational `aROAS` vs. `BQML mROAS` vs. causal `iROAS`
- Solo `1-in-10` holdout durations (`36.6–98.8 weeks`) vs. Graph-Pooled seasonal designs (`3.5–5.2 weeks`)
- 14-day `TimesFM 3.0` booking forecasts conditioned on Northern EU rainfall & school holiday covariates
- Zero-shot `TabFM` (`AI.PREDICT`) propensity calibration vs. trained `BQML` logistic regression

---

## 6. Agentic Surfaces (BigQuery Data Agent & ADK + Managed MCP Agent)

### Sample Prompts for the ADK Decisioning Agent
1. **End-to-End `Measure → Context → Decide → Act` Audit:**
   > *"Audit our uncalibrated campaigns (`CMP-AFF-DE-ANTALYA-02`, `CMP-SOC-UK-CRETE-07`, and `CMP-DV360-NORDIC-LAPLAND-12`). Contrast OmniMTA aROAS vs causal iROAS, check Knowledge Catalog & Ontology rules, design an in-season holdout (<8 weeks), and check pending decisions in `decision_log`."*
2. **Conversational Data Lineage & Blast Radius:**
   > *"Trace full upstream and downstream data lineage for `decision_log`. What external systems and AI models feed it, and what breaks downstream if our Snowflake CRM feed is delayed?"*
3. **Human-in-the-Loop Execution & Fleet FinOps:**
   > *"Approve `DEC-2026-003`, then estimate our monthly Google Cloud run-rate cost as we scale to 25 domain agents running 80 decisions/day with 85% context caching."*
