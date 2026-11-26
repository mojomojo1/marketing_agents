# Marketing Incrementality, Semantic Graph & Agentic Decisioning Blueprint on Google Cloud

An end-to-end, reproducible reference architecture implementing the **Measure → Context → Decide → Act** causal marketing loop on **Google Cloud**. Built using synthetic **Aurora Holidays** package-travel & charter-capacity data, it demonstrates how to move from one-off attribution deep-dives to **always-on, every-campaign incrementality calibration** with Human-in-the-Loop governance.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph S1["1. Borderless Lakehouse"]
        BQ["BigQuery Native: GA4 + OmniMTA + Spend"]
        BL["Zero-Copy BigLake: Adobe Sessions + Snowflake CRM"]
        GCS["GCS Object Table: Unstructured SOP Playbooks"]
    end

    subgraph S2["2. Semantic Context & Governance"]
        KC["Knowledge Catalog + AI Enrichment + Change Requests"]
        ONT["Enterprise Ontology Graph (TBox + SUBCLASS_OF Axioms)"]
        LIN["End-to-End Cloud Data Lineage"]
    end

    subgraph S3["3. BigQuery Graph & Foundation Models"]
        PG["BigQuery Property Graphs: Orbit & Planning Graph"]
        ML["BQML + TimesFM 3.0 (Weather Covariates) + TabFM"]
        NB["Colab Enterprise Notebook (Power & CUPED)"]
    end

    subgraph S4["4. Agentic Execution"]
        DA["Agentic BigQuery Data Agent (Conversational BI)"]
        ADK["ADK + Managed BigQuery MCP (bigquery.googleapis.com/mcp)"]
        HITL["Decision Log (Human Approval Gate >= EUR 25k)"]
    end

    S1 --> S2 --> S3 --> S4
```

---

## Key Capabilities Covered

1. **Borderless Lakehouse & Unstructured Playbooks (`BigLake` + `AI.GENERATE`)**
   - Joins native BigQuery GA4 touchpoints zero-copy with external **Adobe Analytics** pre-click app/shortlist sessions and **Snowflake CRM** loyalty profiles to quantify the **14-Day Customer Orbit** cannibalization effect (`64%–75%` in-orbit share on voucher affiliates vs. `<17%` on upper-funnel discovery).
   - Queries Markdown experimentation & capacity SOPs directly in Cloud Storage via a BigLake Object Table (`AI.GENERATE`).

2. **Knowledge Catalog, Knowledge Studio Enrichment & Steward Change Requests (`Dataplex`)**
   - Canonical Business Glossary (`aROAS` vs. `mROAS` vs. `iROAS`, `In-Orbit Converter`, `Calibration Lambda`, `Seasonal Power Window`).
   - Gemini AI Documentation (`DATA_DOCUMENTATION`) and Statistical Profile (`DATA_PROFILE`) scans enriching cryptic ETL columns (`mta_aroas_val`, `lmbd_cal_fctr`, `orb_14d_sh_pct`, `chtr_lf_pct`), plus programmatic **Steward Change Requests** (`requestBatchMetadataChange`).

3. **Enterprise Ontology & End-to-End Data Lineage (`ISO GQL` + `Data Lineage API`)**
   - `enterprise_ontology_graph`: `TBox` class hierarchy (`LowerFunnelDemandCapture` → `AffiliateVoucherIntervention`, `CapacityConstrainedCharter`) using ISO GQL `-[:SUBCLASS_OF]->{0,3}` taxonomic subsumption so rules defined once on superclasses govern leaf campaigns automatically.
   - Full provenance & blast-radius lineage (`datalineage.googleapis.com/v1`) from Snowflake/Adobe/GCS through Foundation Models into `decision_log` and Google Ads/DV360 bidding feeds.

4. **BigQuery Modeling & Seasonal Holdout Design (`BigQuery Graph`, `TimesFM 3.0`, `TabFM`, `BQML`)**
   - Solves low-conversion holdout power (`0.46%–1.35%` booking rates where naive `1-in-10` splits take **36–98 weeks**) via Graph Cluster Pooling, Pulse Switchback, Matched Regional Geo-Lift, DV360 Conversion Lift composite funnels, and CUPED covariates (**3.5–5.2 weeks** in-season read).
   - `AI.FORECAST` (`TimesFM 3.0`) with Northern EU rainfall and school-holiday covariates + zero-shot `AI.PREDICT` (`TabFM`) propensity scoring.

5. **Production ADK + Managed BigQuery MCP Decisioning Agent**
   - Connects directly to Google's Managed BigQuery MCP Server (`https://bigquery.googleapis.com/mcp`), logs telemetry via `BigQueryAgentAnalyticsPlugin`, enforces the `EUR 25,000` Human-in-the-Loop approval gate in `decision_log`, and models fleet FinOps (tiered Flash/Pro routing + Vertex AI Context Caching).

---

## Quickstart (5 Steps)

### Prerequisites
- Google Cloud SDK (`gcloud` and `bq` CLI) authenticated (`gcloud auth login` & `gcloud auth application-default login`)
- Python `>= 3.11` (optional: Terraform `>= 1.5`)

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env and set PROJECT_ID=your-gcp-project-id
```

### 2. Install Local Dependencies & Generate Synthetic Data
```bash
make install
make generate
make test
```

### 3. Deploy Full Blueprint (or Run Individual Stages)
```bash
# Optional: Enable APIs & base IAM via Terraform first
make deploy-terraform

# Provision Lakehouse, BigQuery Graphs, TimesFM 3.0, TabFM, Catalog, Ontology, Lineage & Agents
make all
```

### 4. Verify Deployment
```bash
make verify
```

Walk through the interactive SQL, Graph visualizers, Colab Notebook, and Agent prompts in [docs/ARCHITECTURE_AND_DEMO_GUIDE.md](docs/ARCHITECTURE_AND_DEMO_GUIDE.md).

---

## Companion Official Google Open-Source Repositories

Pair this end-to-end decisioning blueprint with Google's specialized open-source libraries:

- **[Google Meridian (`google/meridian`)](https://github.com/google/meridian)** — Bayesian Marketing Mix Modeling (MMM) calibrating ROI curves with causal experiment priors (`Lambda`).
- **[Google Trimmed Match (`google/trimmed_match`)](https://github.com/google/trimmed_match)** — Randomized paired geo-experiment design and power evaluation for heterogeneous markets.
- **[gPS Building Blocks (`google-marketing-solutions/gps_building_blocks`)](https://github.com/google-marketing-solutions/gps_building_blocks)** — GA4 + BigQuery ML propensity and LTV templates.
- **[Google ADK Samples (`google/adk-samples`)](https://github.com/google/adk-samples)** — Modular multi-agent workflows (`data-science` and `marketing-agency`).
- **[Agent Starter Pack (`GoogleCloudPlatform/agent-starter-pack`)](https://github.com/GoogleCloudPlatform/agent-starter-pack)** & **[MCP Toolbox (`googleapis/genai-toolbox`)](https://github.com/googleapis/genai-toolbox)** — Production agent CI/CD scaffolding (`agents-cli`) and database MCP servers.

---

## License

Apache License 2.0 — see [LICENSE](LICENSE). All datasets and brand entities (*Aurora Holidays*, *OmniMTA*) are synthetic.
