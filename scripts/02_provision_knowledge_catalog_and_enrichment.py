#!/usr/bin/env python3
"""
Provisions Google Cloud Knowledge Catalog & Knowledge Studio Assets:
1. Business Glossary (`marketing-incrementality-glossary`) with 2 categories & 6 canonical ROAS/Holdout terms
2. Custom Governance & Steward Review Aspect Types attached to BigQuery catalog entries
3. Gemini AI Documentation (`DATA_DOCUMENTATION`) & Statistical Profile (`DATA_PROFILE`) DataScans on `raw_partner_mta_feed`
4. Pending Steward `ChangeRequests` (`requestBatchMetadataChange`) proposing SOP-grounded column definitions
"""
import json
import os
import subprocess
import time
import urllib.error
import urllib.request


PROJECT_ID = os.environ["PROJECT_ID"]
PROJECT_NUMBER = os.environ.get("PROJECT_NUMBER") or subprocess.check_output(
    ["gcloud", "projects", "describe", PROJECT_ID, "--format=value(projectNumber)"], text=True
).strip()
DATASET_ID = os.environ.get("BQ_DATASET", "marketing_incrementality_hub")
DATAPLEX_LOC = os.environ.get("DATAPLEX_LOCATION", "us")
SCAN_REGION = os.environ.get("REGION", "us-central1")
GLOSSARY_ID = os.environ.get("GLOSSARY_ID", "marketing-incrementality-glossary")


def get_token() -> str:
    return subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def api_call(method: str, url: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": PROJECT_ID,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8")
        if e.code == 409:
            return {"alreadyExists": True}
        print(f"[HTTP {e.code}] {url}: {txt[:400]}")
        raise


def main() -> None:
    token = get_token()
    global_base = f"https://dataplex.googleapis.com/v1/projects/{PROJECT_ID}/locations/global"
    loc_base = f"https://dataplex.googleapis.com/v1/projects/{PROJECT_ID}/locations/{DATAPLEX_LOC}"

    # 1. Business Glossary + Categories + 6 Canonical Terms
    print(f"1. Provisioning Knowledge Catalog Glossary `{GLOSSARY_ID}` ...")
    op = api_call(
        "POST",
        f"{global_base}/glossaries?glossaryId={GLOSSARY_ID}",
        token,
        {
            "displayName": "Marketing Attribution & Causal Incrementality Glossary",
            "description": "Canonical semantic definitions distinguishing OmniMTA aROAS, BQML mROAS, Causal iROAS, Customer Orbit, Calibration Lambda, and Seasonal Power Window.",
        },
    )
    if not op.get("alreadyExists"):
        time.sleep(5)

    g_parent = f"projects/{PROJECT_ID}/locations/global/glossaries/{GLOSSARY_ID}"
    for cid, dname, desc in [
        ("attribution-and-roas-metrics", "Attribution & Return Metrics", "Formulas separating observational MTA ROAS, marginal ROAS, and causal incremental ROAS."),
        ("experimentation-and-orbit-terms", "Incrementality, Orbit & Holdout Governance", "Definitions for 14-day pre-click Customer Orbit, Calibration Lambda, and 8-week Seasonal Power Window."),
    ]:
        api_call("POST", f"{global_base}/glossaries/{GLOSSARY_ID}/categories?categoryId={cid}", token, {"displayName": dname, "description": desc, "parent": g_parent})

    terms = [
        ("omnimta-attributed-roas", "OmniMTA Attributed ROAS (aROAS)", "attribution-and-roas-metrics", "Observational multi-touch attributed revenue / spend. Over-credits voucher affiliates and brand search when customers are already in the 14-day Customer Orbit."),
        ("incremental-roas", "Incremental ROAS (iROAS)", "attribution-and-roas-metrics", "Causal net-new booking revenue per EUR 1 spend verified against a randomized or geo-matched holdout control."),
        ("marginal-roas", "Campaign Marginal ROAS (mROAS)", "attribution-and-roas-metrics", "Slope d(Revenue)/d(Spend) on the campaign BQML response curve; must be multiplied by calibration_lambda before cross-channel allocation."),
        ("in-orbit-converter", "In-Orbit Converter", "experimentation-and-orbit-terms", "A converting household active in the mobile app (>=3 opens), saved resort shortlists (>=1), or repeat CRM tier (>=2 trips) within 14 days pre-click."),
        ("calibration-lambda", "Incrementality Calibration Factor (Lambda)", "experimentation-and-orbit-terms", "Causal multiplier lambda = proven_incremental_roas / omnimta_attributed_roas fed from decision_log back into bidding models."),
        ("seasonal-power-window", "Seasonal Power Window", "experimentation-and-orbit-terms", "Requirement that holdout designs achieve >=80% statistical power within <=8 weeks using Graph Cluster Pooling, Switchback, Geo-Lift, or Conversion Lift."),
    ]
    for tid, dname, cat_id, desc in terms:
        api_call("POST", f"{global_base}/glossaries/{GLOSSARY_ID}/terms?termId={tid}", token, {"displayName": dname, "description": desc, "parent": f"{g_parent}/categories/{cat_id}"})

    # 2. Custom Governance Aspect Type on Core Tables
    aspect_id = "marketing-governance-context"
    op_asp = api_call(
        "POST",
        f"{loc_base}/aspectTypes?aspectTypeId={aspect_id}",
        token,
        {
            "displayName": "Marketing Science & Decisioning Context",
            "metadataTemplate": {
                "name": "MarketingGovernanceTemplate",
                "type": "record",
                "recordFields": [
                    {"name": "domain_steward", "type": "string", "index": 1},
                    {"name": "blueprint_layer", "type": "string", "index": 2},
                    {"name": "agent_grounding_notes", "type": "string", "index": 3},
                ],
            },
        },
    )
    if not op_asp.get("alreadyExists"):
        time.sleep(4)

    aspect_key = f"{PROJECT_NUMBER}.{DATAPLEX_LOC}.{aspect_id}"
    aspect_type_path = f"projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}/aspectTypes/{aspect_id}"
    for tbl_name, layer, notes in [
        ("campaigns", "MEASURE_ATTRIBUTION", "Contrast omnimta_attributed_roas vs prior_estimated_iroas and check in_orbit_converter_share."),
        ("holdout_designs", "HOLDOUT_POWER_DESIGN", "Use cluster pooling whenever naive_10pct_user_holdout_weeks > 8.0."),
        ("decision_log", "IMMUTABLE_DECISION_LOG", "Budget shifts >= EUR 25,000 require approval_status = PENDING_HUMAN_APPROVAL."),
    ]:
        entry_path = f"projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{PROJECT_ID}/datasets/{DATASET_ID}/tables/{tbl_name}"
        api_call("PATCH", f"https://dataplex.googleapis.com/v1/{entry_path}?updateMask=aspects", token, {"name": entry_path, "aspects": {aspect_key: {"aspectType": aspect_type_path, "data": {"domain_steward": "Marketing Science Guild", "blueprint_layer": layer, "agent_grounding_notes": notes}}}})

    # 3. Gemini AI Documentation & Data Profile Scans on cryptic `raw_partner_mta_feed`
    bq_res = f"//bigquery.googleapis.com/projects/{PROJECT_ID}/datasets/{DATASET_ID}/tables/raw_partner_mta_feed"
    for scan_type, scan_id, disp in [
        ("data-documentation", "partner-feed-ai-doc-enrichment", "Partner & MTA Feed — Gemini AI Documentation Enrichment"),
        ("data-profile", "partner-feed-profile-enrichment", "Partner & MTA Feed — Automated Statistical Profile"),
    ]:
        subprocess.run(
            f"gcloud dataplex datascans describe {scan_id} --location={SCAN_REGION} --project={PROJECT_ID} >/dev/null 2>&1 || "
            f"gcloud dataplex datascans create {scan_type} {scan_id} --project={PROJECT_ID} --location={SCAN_REGION} "
            f"--display-name='{disp}' --data-source-resource='{bq_res}' --enable-catalog-publishing",
            shell=True,
            check=True,
        )
        subprocess.run(["gcloud", "dataplex", "datascans", "run", scan_id, f"--project={PROJECT_ID}", f"--location={SCAN_REGION}"], check=False)

    # 4. Submit Knowledge Studio Steward ChangeRequest (`requestBatchMetadataChange`)
    raw_entry = f"projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{PROJECT_ID}/datasets/{DATASET_ID}/tables/raw_partner_mta_feed"
    api_call(
        "POST",
        f"https://dataplex.googleapis.com/v1/projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}/entryGroups/@bigquery:requestBatchMetadataChange",
        token,
        {
            "justification": "Knowledge Studio AI Enrichment: Ground cryptic partner feed columns (mta_aroas_val, est_iroas_val, lmbd_cal_fctr, orb_14d_sh_pct, chtr_lf_pct) in the Business Glossary and SOP guardrails.",
            "changePayload": {
                "name": f"projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOC}/entryGroups/@bigquery",
                "description": {"content": "Knowledge Studio Enrichment — SOP-Grounded Column Definitions for raw_partner_mta_feed"},
                "changes": [
                    {
                        "updateEntryRequest": {
                            "updateMask": "aspects",
                            "aspectKeys": ["655216118709.global.descriptions"],
                            "entry": {
                                "name": raw_entry,
                                "aspects": {
                                    "655216118709.global.descriptions": {
                                        "aspectType": "projects/655216118709/locations/global/aspectTypes/descriptions",
                                        "data": {
                                            "userManaged": True,
                                            "description": "Weekly partner & channel performance feed calibrated with Lambda and charter load-factor guardrails.",
                                            "fields": [
                                                {"name": "mta_aroas_val", "description": "[Glossary: OmniMTA Attributed ROAS (aROAS)] Observational multi-touch attributed revenue / spend."},
                                                {"name": "est_iroas_val", "description": "[Glossary: Incremental ROAS (iROAS)] Causal incremental booking revenue per EUR 1 spend."},
                                                {"name": "lmbd_cal_fctr", "description": "[Glossary: Incrementality Calibration Factor (Lambda)] Causal ratio iROAS / aROAS."},
                                                {"name": "orb_14d_sh_pct", "description": "[Glossary: In-Orbit Converter %] Share of converters active in App/CRM within 14d pre-click."},
                                                {"name": "chtr_lf_pct", "description": "[Ontology: CapacityConstrainedCharter] Charter seat load factor % (cap >= 92%)."},
                                            ],
                                        },
                                    }
                                },
                            },
                        }
                    }
                ],
            },
        },
    )
    print("Knowledge Catalog Glossary, Aspects, Enrichment Scans & Steward ChangeRequest Ready!")


if __name__ == "__main__":
    main()
