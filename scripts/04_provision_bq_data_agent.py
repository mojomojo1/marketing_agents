#!/usr/bin/env python3
"""
Provisions the Agentic BigQuery Conversational Analytics Data Agent
(`geminidataanalytics.googleapis.com/v1beta`) grounded in Knowledge Catalog semantic rules.
"""
import json
import os
import subprocess
import urllib.error
import urllib.request

PROJECT_ID = os.environ["PROJECT_ID"]
DATASET_ID = os.environ.get("BQ_DATASET", "marketing_incrementality_hub")
AGENT_ID = os.environ.get("BQ_DATA_AGENT_ID", "marketing-incrementality-bq-agent")


def main() -> None:
    token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    gda_base = f"https://geminidataanalytics.googleapis.com/v1beta/projects/{PROJECT_ID}/locations/global"
    tables = [
        "campaigns", "destinations", "orbit_segments", "experiment_clusters",
        "holdout_designs", "decision_log", "timesfm3_corridor_forecasts",
        "tabfm_customer_uplift_scores", "playbook_extracted_rules",
        "adobe_session_events_biglake", "snowflake_crm_profiles_biglake",
        "raw_partner_mta_feed", "lineage_catalog_edges",
    ]
    body = {
        "displayName": "Marketing Incrementality & Holdout Data Agent",
        "description": "Conversational Analytics Data Agent comparing OmniMTA aROAS vs BQML mROAS vs causal iROAS, auditing Customer Orbit overlap across GA4/Adobe/Snowflake BigLake, designing seasonal holdouts, and tracing lineage.",
        "dataAnalyticsAgent": {
            "publishedContext": {
                "systemInstruction": (
                    "You are the Marketing Science & Incrementality BigQuery Data Agent.\n"
                    "1. OmniMTA Attributed ROAS (omnimta_attributed_roas) over-credits high-orbit affiliate and brand search campaigns. Always compare it against prior_estimated_iroas, proven_incremental_roas, and calibration_lambda.\n"
                    "2. In-Orbit Converters (in_orbit_converter_share) are households active in the mobile app or Snowflake CRM within 14d pre-click.\n"
                    "3. Seasonal Power Window: any campaign where naive_10pct_holdout_weeks > 8.0 must use cluster pooling via experiment_clusters / holdout_designs.\n"
                    "4. Budget shifts >= EUR 25,000 require Human-in-the-Loop approval in decision_log.\n"
                    "5. Use lineage_catalog_edges to answer upstream provenance and downstream impact questions."
                ),
                "datasourceReferences": {
                    "bq": {"tableReferences": [{"projectId": PROJECT_ID, "datasetId": DATASET_ID, "tableId": t} for t in tables]}
                },
            }
        },
    }
    req = urllib.request.Request(
        f"{gda_base}/dataAgents?dataAgentId={AGENT_ID}",
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": PROJECT_ID, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            print("Created BigQuery Data Agent:", json.loads(resp.read().decode("utf-8")).get("name"))
    except urllib.error.HTTPError as e:
        if e.code == 409:
            print(f"BigQuery Data Agent `{AGENT_ID}` already exists.")
        else:
            raise


if __name__ == "__main__":
    main()
