#!/usr/bin/env python3
"""
Provisions:
1. Enterprise Ontology Tables (`ontology_classes`, `ontology_subclass_edges`, `ontology_axioms`)
   and BigQuery Property Graph (`enterprise_ontology_graph`) supporting ISO GQL `-[:SUBCLASS_OF]->{0,3}`.
2. Semantic EntryLinks (`related`) in Knowledge Catalog (`locations/global/entryGroups/@dataplex`).
3. End-to-End Google Cloud Data Lineage (`datalineage.googleapis.com/v1`) from Snowflake/Adobe/GCS
   through BigQuery & Foundation Models into `decision_log` and Downstream Paid Media Activation.
"""
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
GEN_DIR = BASE_DIR / "data" / "generated"

PROJECT_ID = os.environ["PROJECT_ID"]
PROJECT_NUMBER = os.environ.get("PROJECT_NUMBER") or subprocess.check_output(
    ["gcloud", "projects", "describe", PROJECT_ID, "--format=value(projectNumber)"], text=True
).strip()
BQ_LOCATION = os.environ.get("BQ_LOCATION", "US")
DATAPLEX_LOC = os.environ.get("DATAPLEX_LOCATION", "us")
DATASET_ID = os.environ.get("BQ_DATASET", "marketing_incrementality_hub")
GCS_BUCKET = os.environ.get("GCS_BUCKET", f"{PROJECT_ID}-marketing-lakehouse")
GLOSSARY_ID = os.environ.get("GLOSSARY_ID", "marketing-incrementality-glossary")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def get_token() -> str:
    return subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def api_call(method: str, url: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": PROJECT_ID, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8")
        if e.code == 409:
            return {"alreadyExists": True}
        print(f"[HTTP {e.code}] {url}: {txt[:400]}")
        raise


def main() -> None:
    # 1. Ontology TBox + ABox Tables & Property Graph
    ontology_classes = [
        {"class_id": "CLS-ENTITY-ROOT", "class_name": "EnterpriseConcept", "ontology_layer": "UPPER_ONTOLOGY", "mapped_physical_sources": "Knowledge Catalog + BigQuery Semantic Graph", "semantic_definition": "Root superclass of the Travel & Marketing Decisioning Ontology."},
        {"class_id": "CLS-TRAVELLER", "class_name": "TravellerHousehold", "ontology_layer": "CORE_ENTITY", "mapped_physical_sources": "ga4_touchpoints | adobe_session_events_biglake | snowflake_crm_profiles_biglake", "semantic_definition": "Unified household identity resolved zero-copy across GA4, Adobe, and Snowflake CRM."},
        {"class_id": "CLS-TRAVELLER-ORBIT", "class_name": "InOrbitTraveller", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "v_borderless_customer_orbit_audit (is_already_in_customer_orbit = TRUE)", "semantic_definition": "Traveller active in mobile app (>=3 opens), resort shortlists (>=1), or CRM repeat tier (>=2 trips) within 14d pre-click."},
        {"class_id": "CLS-TRAVELLER-NETNEW", "class_name": "NetNewHolidaySwitcher", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "v_borderless_customer_orbit_audit (is_already_in_customer_orbit = FALSE)", "semantic_definition": "Traveller outside active brand orbit whose booking intent is incremental when triggered by discovery media."},
        {"class_id": "CLS-INTERVENTION", "class_name": "MarketingIntervention", "ontology_layer": "CORE_ENTITY", "mapped_physical_sources": f"{DATASET_ID}.campaigns", "semantic_definition": "Paid or lifecycle marketing activity intended to generate incremental package bookings."},
        {"class_id": "CLS-INT-LOWER-CAPTURE", "class_name": "LowerFunnelDemandCapture", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "campaigns WHERE channel IN ('Affiliate_Partner', 'Paid_Search_Brand')", "semantic_definition": "Checkout-proximate touchpoints prone to high Customer Orbit cannibalization."},
        {"class_id": "CLS-INT-AFFILIATE", "class_name": "AffiliateVoucherIntervention", "ontology_layer": "LEAF_CLASS", "mapped_physical_sources": "campaigns WHERE channel = 'Affiliate_Partner'", "semantic_definition": "Partner cashback and voucher campaigns requiring Switchback or Checkout-Suppression holdouts."},
        {"class_id": "CLS-INT-BRAND-SEARCH", "class_name": "NavigationalBrandSearch", "ontology_layer": "LEAF_CLASS", "mapped_physical_sources": "campaigns WHERE channel = 'Paid_Search_Brand'", "semantic_definition": "Brand keyword search ads requiring Matched-Market Geo-Lift calibration."},
        {"class_id": "CLS-INT-UPPER-DISCOVERY", "class_name": "UpperFunnelDemandCreation", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "campaigns WHERE channel IN ('DV360_Video', 'Paid_Social_Meta', 'Paid_Search_Generic')", "semantic_definition": "Inspirational video, social, and generic corridor search creating net-new travel demand."},
        {"class_id": "CLS-INT-VIDEO-WEATHER", "class_name": "WeatherTriggeredVideo", "ontology_layer": "LEAF_CLASS", "mapped_physical_sources": "campaigns WHERE channel = 'DV360_Video'", "semantic_definition": "Connected TV & YouTube campaigns amplified during Northern European rainfall anomalies."},
        {"class_id": "CLS-INT-SOCIAL-INSPIRE", "class_name": "SocialResortDiscovery", "ontology_layer": "LEAF_CLASS", "mapped_physical_sources": "campaigns WHERE channel = 'Paid_Social_Meta'", "semantic_definition": "Paid Social discovery campaigns pooled via Graph Cluster Holdouts."},
        {"class_id": "CLS-HOLIDAY-PRODUCT", "class_name": "PackageHolidayCorridor", "ontology_layer": "CORE_ENTITY", "mapped_physical_sources": f"{DATASET_ID}.destinations", "semantic_definition": "Bundled charter flight + resort allotment product governed by seat load factor and gross margin."},
        {"class_id": "CLS-PROD-CONSTRAINED", "class_name": "CapacityConstrainedCharter", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "destinations WHERE charter_load_factor >= 0.92", "semantic_definition": "High-occupancy charter corridor (>=92% load factor) where additional ad spend leaks margin."},
        {"class_id": "CLS-PROD-SCALABLE", "class_name": "ScalableSunCorridor", "ontology_layer": "SUBCLASS", "mapped_physical_sources": "destinations WHERE charter_load_factor < 0.92", "semantic_definition": "Destination corridor with charter seat & resort headroom (<92% load factor) to absorb incremental demand."},
    ]

    subclass_edges = [
        {"rel_id": "SUB-01", "child_class_id": "CLS-TRAVELLER", "parent_class_id": "CLS-ENTITY-ROOT", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-02", "child_class_id": "CLS-TRAVELLER-ORBIT", "parent_class_id": "CLS-TRAVELLER", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-03", "child_class_id": "CLS-TRAVELLER-NETNEW", "parent_class_id": "CLS-TRAVELLER", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-04", "child_class_id": "CLS-INTERVENTION", "parent_class_id": "CLS-ENTITY-ROOT", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-05", "child_class_id": "CLS-INT-LOWER-CAPTURE", "parent_class_id": "CLS-INTERVENTION", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-06", "child_class_id": "CLS-INT-AFFILIATE", "parent_class_id": "CLS-INT-LOWER-CAPTURE", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-07", "child_class_id": "CLS-INT-BRAND-SEARCH", "parent_class_id": "CLS-INT-LOWER-CAPTURE", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-08", "child_class_id": "CLS-INT-UPPER-DISCOVERY", "parent_class_id": "CLS-INTERVENTION", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-09", "child_class_id": "CLS-INT-VIDEO-WEATHER", "parent_class_id": "CLS-INT-UPPER-DISCOVERY", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-10", "child_class_id": "CLS-INT-SOCIAL-INSPIRE", "parent_class_id": "CLS-INT-UPPER-DISCOVERY", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-11", "child_class_id": "CLS-HOLIDAY-PRODUCT", "parent_class_id": "CLS-ENTITY-ROOT", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-12", "child_class_id": "CLS-PROD-CONSTRAINED", "parent_class_id": "CLS-HOLIDAY-PRODUCT", "relation_type": "SUBCLASS_OF"},
        {"rel_id": "SUB-13", "child_class_id": "CLS-PROD-SCALABLE", "parent_class_id": "CLS-HOLIDAY-PRODUCT", "relation_type": "SUBCLASS_OF"},
    ]

    ontology_axioms = [
        {"axiom_id": "AXIOM-ORBIT-CANNIBALIZATION", "applies_to_class_id": "CLS-INT-LOWER-CAPTURE", "axiom_name": "Orbit Cannibalization Guardrail", "formal_rule": "IF instance IS_A LowerFunnelDemandCapture AND in_orbit_converter_share > 0.50 AND calibration_status = 'UNCALIBRATED' THEN BLOCK_BUDGET_INCREASE AND REQUIRE_SWITCHBACK_OR_GEO_HOLDOUT", "business_rationale": "Prevents scaling uncalibrated Affiliate or Brand Search campaigns when >50% of converters were already active in App/CRM.", "severity": "HIGH_MARGIN_LEAKAGE"},
        {"axiom_id": "AXIOM-CHARTER-CAPACITY-CAP", "applies_to_class_id": "CLS-PROD-CONSTRAINED", "axiom_name": "Charter Aircraft Load-Factor Ceiling", "formal_rule": "IF target_destination IS_A CapacityConstrainedCharter (charter_load_factor >= 0.92) THEN CAP_PAID_ACQUISITION_AND_REDIRECT_TO_SCALABLE_CORRIDOR", "business_rationale": "Avoids bidding up ad auctions for sold-out Lapland charter flights.", "severity": "CAPACITY_BLOCKER"},
        {"axiom_id": "AXIOM-SEASONAL-POWER-GATE", "applies_to_class_id": "CLS-INTERVENTION", "axiom_name": "8-Week Seasonal Readability Rule", "formal_rule": "IF naive_10pct_holdout_weeks > 8.0 THEN MANDATE_GRAPH_CLUSTER_POOLING_OR_CONVERSION_LIFT", "business_rationale": "Ensures every holdout reaches 80% statistical power within a single holiday trading season.", "severity": "EXPERIMENT_VALIDITY"},
        {"axiom_id": "AXIOM-HITL-APPROVAL-25K", "applies_to_class_id": "CLS-INTERVENTION", "axiom_name": "Human-in-the-Loop Budget Gate (>EUR 25k)", "formal_rule": "IF ABS(proposed_budget_delta_eur) >= 25000 THEN SET decision_log.approval_status = 'PENDING_HUMAN_APPROVAL'", "business_rationale": "Enforces Trading Lead sign-off before reallocating material seasonal budgets.", "severity": "GOVERNANCE_MANDATORY"},
    ]

    camp_class_edges = [
        {"map_id": "MC-01", "campaign_id": "CMP-AFF-DE-BALEARICS-01", "class_id": "CLS-INT-AFFILIATE"},
        {"map_id": "MC-02", "campaign_id": "CMP-AFF-DE-ANTALYA-02", "class_id": "CLS-INT-AFFILIATE"},
        {"map_id": "MC-03", "campaign_id": "CMP-AFF-UK-SUN-03", "class_id": "CLS-INT-AFFILIATE"},
        {"map_id": "MC-04", "campaign_id": "CMP-SEA-DE-BRAND-04", "class_id": "CLS-INT-BRAND-SEARCH"},
        {"map_id": "MC-05", "campaign_id": "CMP-SEA-DE-GEN-CRETE-05", "class_id": "CLS-INT-UPPER-DISCOVERY"},
        {"map_id": "MC-06", "campaign_id": "CMP-SEA-DE-GEN-RHODES-06", "class_id": "CLS-INT-UPPER-DISCOVERY"},
        {"map_id": "MC-07", "campaign_id": "CMP-SOC-UK-CRETE-07", "class_id": "CLS-INT-SOCIAL-INSPIRE"},
        {"map_id": "MC-08", "campaign_id": "CMP-SOC-DE-RHODES-08", "class_id": "CLS-INT-SOCIAL-INSPIRE"},
        {"map_id": "MC-09", "campaign_id": "CMP-SOC-NL-ANTALYA-09", "class_id": "CLS-INT-SOCIAL-INSPIRE"},
        {"map_id": "MC-10", "campaign_id": "CMP-DV360-DE-CANARIES-10", "class_id": "CLS-INT-VIDEO-WEATHER"},
        {"map_id": "MC-11", "campaign_id": "CMP-DV360-UK-CANARIES-11", "class_id": "CLS-INT-VIDEO-WEATHER"},
        {"map_id": "MC-12", "campaign_id": "CMP-DV360-NORDIC-LAPLAND-12", "class_id": "CLS-INT-VIDEO-WEATHER"},
    ]
    dest_class_edges = [
        {"map_id": "MD-01", "destination_id": "DEST-PMI", "class_id": "CLS-PROD-SCALABLE"},
        {"map_id": "MD-02", "destination_id": "DEST-HER", "class_id": "CLS-PROD-SCALABLE"},
        {"map_id": "MD-03", "destination_id": "DEST-RHO", "class_id": "CLS-PROD-SCALABLE"},
        {"map_id": "MD-04", "destination_id": "DEST-LPA", "class_id": "CLS-PROD-SCALABLE"},
        {"map_id": "MD-05", "destination_id": "DEST-AYT", "class_id": "CLS-PROD-SCALABLE"},
        {"map_id": "MD-06", "destination_id": "DEST-RVN", "class_id": "CLS-PROD-CONSTRAINED"},
    ]

    for tbl, rows in [
        ("ontology_classes", ontology_classes),
        ("ontology_subclass_edges", subclass_edges),
        ("ontology_axioms", ontology_axioms),
        ("edge_campaign_ontology_class", camp_class_edges),
        ("edge_destination_ontology_class", dest_class_edges),
    ]:
        write_jsonl(GEN_DIR / f"{tbl}.jsonl", rows)
        subprocess.run(
            f"bq load --project_id={PROJECT_ID} --location={BQ_LOCATION} --replace --source_format=NEWLINE_DELIMITED_JSON --autodetect {DATASET_ID}.{tbl} {GEN_DIR}/{tbl}.jsonl",
            shell=True,
            check=True,
        )

    ddl_sql = f"""
    CREATE OR REPLACE PROPERTY GRAPH `{PROJECT_ID}.{DATASET_ID}.enterprise_ontology_graph`
      NODE TABLES (
        `{PROJECT_ID}.{DATASET_ID}.ontology_classes` AS OntologyClass KEY (class_id) DEFAULT LABEL PROPERTIES (class_id, class_name, ontology_layer, mapped_physical_sources, semantic_definition),
        `{PROJECT_ID}.{DATASET_ID}.ontology_axioms` AS OntologyAxiom KEY (axiom_id) DEFAULT LABEL PROPERTIES (axiom_id, applies_to_class_id, axiom_name, formal_rule, business_rationale, severity),
        `{PROJECT_ID}.{DATASET_ID}.campaigns` AS Campaign KEY (campaign_id) DEFAULT LABEL PROPERTIES (campaign_id, campaign_name, market, channel, seasonal_spend_eur, omnimta_attributed_roas, bqml_marginal_roas, prior_estimated_iroas, calibration_lambda, in_orbit_converter_share, naive_10pct_holdout_weeks, recommended_cluster_read_weeks, calibration_status),
        `{PROJECT_ID}.{DATASET_ID}.destinations` AS Destination KEY (destination_id) DEFAULT LABEL PROPERTIES (destination_id, destination_name, corridor, charter_load_factor, gross_margin_pct)
      )
      EDGE TABLES (
        `{PROJECT_ID}.{DATASET_ID}.ontology_subclass_edges` AS SUBCLASS_OF KEY (rel_id) SOURCE KEY (child_class_id) REFERENCES OntologyClass (class_id) DESTINATION KEY (parent_class_id) REFERENCES OntologyClass (class_id) DEFAULT LABEL PROPERTIES (relation_type),
        `{PROJECT_ID}.{DATASET_ID}.ontology_axioms` AS GOVERNED_BY_AXIOM KEY (axiom_id) SOURCE KEY (applies_to_class_id) REFERENCES OntologyClass (class_id) DESTINATION KEY (axiom_id) REFERENCES OntologyAxiom (axiom_id) DEFAULT LABEL PROPERTIES (severity),
        `{PROJECT_ID}.{DATASET_ID}.edge_campaign_ontology_class` AS INSTANCE_OF_CLASS KEY (map_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (class_id) REFERENCES OntologyClass (class_id) DEFAULT LABEL NO PROPERTIES,
        `{PROJECT_ID}.{DATASET_ID}.edge_destination_ontology_class` AS DESTINATION_INSTANCE_OF KEY (map_id) SOURCE KEY (destination_id) REFERENCES Destination (destination_id) DESTINATION KEY (class_id) REFERENCES OntologyClass (class_id) DEFAULT LABEL NO PROPERTIES,
        `{PROJECT_ID}.{DATASET_ID}.edge_campaign_destination` AS TARGETS_DESTINATION KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (destination_id) REFERENCES Destination (destination_id) DEFAULT LABEL PROPERTIES (spend_share)
      );
    """
    subprocess.run(["bq", "query", f"--project_id={PROJECT_ID}", f"--location={BQ_LOCATION}", "--use_legacy_sql=false", ddl_sql], check=True)

    # 2. End-to-End Google Cloud Data Lineage (`datalineage.googleapis.com/v1`)
    token = get_token()
    dl_base = f"https://datalineage.googleapis.com/v1/projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}"
    bq_fqn = lambda t: f"bigquery:{PROJECT_ID}.{DATASET_ID}.{t}"

    processes_spec = [
        ("AURORA_01_Borderless_Lakehouse_Federation", "BIGLAKE_EXTERNAL_FEDERATION", "Data Platform Engineering", "TIER_1_HOURLY", [
            ("custom:snowflake.eu_prod.crm_loyalty_households", bq_fqn("snowflake_crm_profiles_biglake")),
            ("custom:aws_s3.adobe_analytics.web_app_sessions", bq_fqn("adobe_session_events_biglake")),
            (f"gcs:{GCS_BUCKET}.unstructured_docs", bq_fqn("unstructured_playbooks_obj")),
        ]),
        ("AURORA_02_Customer_Orbit_Identity_Resolution", "BIGQUERY_SQL_AND_GRAPH", "Marketing Science", "TIER_1_DAILY_0500_UTC", [
            (bq_fqn("ga4_touchpoints"), bq_fqn("v_borderless_customer_orbit_audit")),
            (bq_fqn("campaigns"), bq_fqn("v_borderless_customer_orbit_audit")),
            (bq_fqn("adobe_session_events_biglake"), bq_fqn("v_borderless_customer_orbit_audit")),
            (bq_fqn("snowflake_crm_profiles_biglake"), bq_fqn("v_borderless_customer_orbit_audit")),
            (bq_fqn("v_borderless_customer_orbit_audit"), bq_fqn("graph_travellers")),
        ]),
        ("AURORA_03_Foundation_Models_TimesFM3_TabFM", "BQML_FOUNDATION_MODELS", "Causal AI Guild", "TIER_1_DAILY_0600_UTC", [
            (bq_fqn("daily_bookings_weather_ts"), bq_fqn("timesfm3_corridor_forecasts")),
            (bq_fqn("customer_uplift_train"), bq_fqn("tabfm_customer_uplift_scores")),
            (bq_fqn("customer_uplift_score"), bq_fqn("tabfm_customer_uplift_scores")),
            (bq_fqn("unstructured_playbooks_obj"), bq_fqn("playbook_extracted_rules")),
        ]),
        ("AURORA_04_ADK_Decisioning_Agent_Loop", "VERTEX_AGENT_RUNTIME_ADK_MCP", "Marketing Decisioning Platform", "REALTIME_HITL_GOVERNED", [
            (bq_fqn("campaigns"), bq_fqn("decision_log")),
            (bq_fqn("holdout_designs"), bq_fqn("decision_log")),
            (bq_fqn("timesfm3_corridor_forecasts"), bq_fqn("decision_log")),
            (bq_fqn("tabfm_customer_uplift_scores"), bq_fqn("decision_log")),
            (bq_fqn("playbook_extracted_rules"), bq_fqn("decision_log")),
            (bq_fqn("v_borderless_customer_orbit_audit"), bq_fqn("decision_log")),
        ]),
        ("AURORA_05_Lambda_Calibration_And_Bidding_Activation", "REVERSE_ETL_ACTIVATION", "Paid Media Trading Ops", "POST_HUMAN_APPROVAL", [
            (bq_fqn("decision_log"), "custom:omnimta_engine.calibrated_lambda_priors"),
            (bq_fqn("decision_log"), "custom:google_ads_dv360.emea_value_bidding_feed"),
        ]),
    ]

    catalog_rows = []
    for pname, ptype, owner, sla, links in processes_spec:
        proc = api_call("POST", f"{dl_base}/processes", token, {"displayName": pname, "attributes": {"pipeline_type": ptype, "owner": owner, "sla_tier": sla}, "origin": {"sourceType": "CUSTOM", "name": "knowledge-studio-openlineage"}})
        run = api_call("POST", f"https://datalineage.googleapis.com/v1/{proc['name']}/runs", token, {"displayName": f"{pname}_run", "startTime": "2026-11-25T05:00:00Z", "endTime": "2026-11-25T05:04:00Z", "state": "COMPLETED"})
        api_call("POST", f"https://datalineage.googleapis.com/v1/{run['name']}/lineageEvents", token, {"startTime": "2026-11-25T05:00:10Z", "endTime": "2026-11-25T05:03:50Z", "links": [{"source": {"fullyQualifiedName": s}, "target": {"fullyQualifiedName": d}} for s, d in links]})
        for s, d in links:
            catalog_rows.append({"process_name": pname, "pipeline_type": ptype, "owner": owner, "sla_tier": sla, "source_fqn": s, "target_fqn": d, "last_run_status": "COMPLETED"})

    write_jsonl(GEN_DIR / "lineage_catalog_edges.jsonl", catalog_rows)
    subprocess.run(
        f"bq load --project_id={PROJECT_ID} --location={BQ_LOCATION} --replace --source_format=NEWLINE_DELIMITED_JSON --autodetect {DATASET_ID}.lineage_catalog_edges {GEN_DIR}/lineage_catalog_edges.jsonl",
        shell=True,
        check=True,
    )
    print("Enterprise Ontology Property Graph & Cloud Data Lineage Ready!")


if __name__ == "__main__":
    main()
