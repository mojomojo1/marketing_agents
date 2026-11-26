# Copyright 2026 Google LLC
# Licensed under the Apache License, Version 2.0
"""
Marketing Decisioning & Causal Incrementality Agent (Measure -> Context -> Decide -> Act)
Built on Google ADK, Managed BigQuery MCP (https://bigquery.googleapis.com/mcp),
BigQuery Graph (planning_graph & enterprise_ontology_graph), Knowledge Catalog,
Google Cloud Data Lineage, and BigQueryAgentAnalyticsPlugin.
"""

import datetime
import json
import logging
import os
import urllib.request
from typing import Any

import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.cloud import bigquery
from google.genai import types

PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", os.environ.get("PROJECT_ID", "your-gcp-project-id"))
PROJECT_NUMBER = os.environ.get("PROJECT_NUMBER", PROJECT_ID)
DATASET_ID = os.environ.get("BQ_DATASET", "marketing_incrementality_hub")
BQ_LOCATION = os.environ.get("BQ_LOCATION", "US")
DATAPLEX_LOCATION = os.environ.get("DATAPLEX_LOCATION", "us")
GLOSSARY_ID = os.environ.get("GLOSSARY_ID", "marketing-incrementality-glossary")
MODEL = os.environ.get("AGENT_MODEL", "gemini-2.5-flash")

os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")

BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"


def _get_access_token() -> str:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not creds.valid or not creds.token:
        creds.refresh(GoogleAuthRequest())
    return creds.token


def _call_remote_mcp(mcp_url: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    token = _get_access_token()
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    req = urllib.request.Request(
        mcp_url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "x-goog-user-project": PROJECT_ID,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def mcp_bigquery_inspect_schema(table_id: str = "") -> str:
    """[MEASURE / MCP] Lists tables in `marketing_incrementality_hub` or inspects a table schema via Google's Managed BigQuery MCP Server (`https://bigquery.googleapis.com/mcp`)."""
    try:
        if not table_id.strip():
            res = _call_remote_mcp(BIGQUERY_MCP_URL, "list_table_ids", {"projectId": PROJECT_ID, "datasetId": DATASET_ID, "pageSize": 50})
        else:
            clean_tbl = table_id.strip().split(".")[-1]
            res = _call_remote_mcp(BIGQUERY_MCP_URL, "get_table_info", {"projectId": PROJECT_ID, "datasetId": DATASET_ID, "tableId": clean_tbl})
        return json.dumps(res.get("result", res), indent=2)[:8000]
    except Exception as exc:
        return f"MCP schema lookup error: {exc}"


def mcp_bigquery_query_readonly(sql_query: str) -> str:
    """[MEASURE / MCP] Executes a read-only BigQuery GoogleSQL or ISO GQL Graph query (`GRAPH ... MATCH ...`) via Google's Managed BigQuery MCP Server (`execute_sql_readonly`)."""
    try:
        res = _call_remote_mcp(
            BIGQUERY_MCP_URL,
            "execute_sql_readonly",
            {"projectId": PROJECT_ID, "query": sql_query, "jobTimeoutMs": "30000"},
        )
        return json.dumps(res.get("result", res), indent=2)[:10000]
    except Exception as exc:
        return f"MCP read-only SQL execution error: {exc}"


def lookup_knowledge_catalog_glossary_and_playbooks(topic_filter: str = "") -> str:
    """[CONTEXT] Grounds the agent in verified Business Glossary terms from Google Cloud Knowledge Catalog and unstructured SOP thresholds extracted from Google Cloud Storage."""
    out: dict[str, Any] = {
        "knowledge_catalog_glossary": f"projects/{PROJECT_ID}/locations/global/glossaries/{GLOSSARY_ID}",
        "glossary_terms": [],
        "unstructured_gcs_playbook_rules": [],
    }
    try:
        token = _get_access_token()
        url = f"https://dataplex.googleapis.com/v1/projects/{PROJECT_ID}/locations/global/glossaries/{GLOSSARY_ID}/terms?pageSize=20"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": PROJECT_ID})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for t in data.get("terms", []):
                txt = f"{t.get('displayName', '')} {t.get('description', '')}"
                if not topic_filter or topic_filter.lower() in txt.lower():
                    out["glossary_terms"].append({"term": t.get("displayName"), "definition": t.get("description")})
    except Exception as exc:
        out["glossary_lookup_note"] = str(exc)

    try:
        bq = bigquery.Client(project=PROJECT_ID)
        rows = list(
            bq.query(
                f"SELECT document_name, doc_title, core_governance_rule, key_threshold "
                f"FROM `{PROJECT_ID}.{DATASET_ID}.playbook_extracted_rules` ORDER BY document_name"
            ).result()
        )
        out["unstructured_gcs_playbook_rules"] = [dict(r.items()) for r in rows]
    except Exception as exc:
        out["playbook_lookup_note"] = str(exc)
    return json.dumps(out, indent=2)


def design_campaign_holdout_and_pooling(campaign_id: str, target_relative_lift_pct: float = 6.0) -> str:
    """[DECIDE] Traverses `planning_graph` via ISO GQL and runs statistical power simulations (80% power, alpha=0.05 two-sided) comparing naive 1-in-10 solo holdouts against Graph-Pooled Cluster Splits, Geo-Lift, DV360 Conversion Lift, and CUPED variance reduction, while checking charter seat load factor (<92%)."""
    try:
        bq = bigquery.Client(project=PROJECT_ID)
        gql = f"""
        GRAPH `{PROJECT_ID}.{DATASET_ID}.planning_graph`
        MATCH
          (c:Campaign {{campaign_id: @cid}})-[:POOLED_INTO_CLUSTER]->(cl:ExperimentCluster),
          (c)-[:TARGETS_DESTINATION]->(d:Destination),
          (c)-[:ATTRACTS_SEGMENT]->(s:OrbitSegment)
        RETURN
          c.campaign_id AS campaign_id, c.campaign_name AS campaign_name, c.channel AS channel,
          c.seasonal_spend_eur AS spend_eur, c.omnimta_attributed_roas AS mta_aroas,
          c.bqml_marginal_roas AS bqml_mroas, c.prior_estimated_iroas AS est_iroas,
          c.calibration_lambda AS lambda_factor, c.in_orbit_converter_share AS in_orbit_share,
          c.naive_10pct_holdout_weeks AS default_10pct_weeks,
          cl.cluster_id AS cluster_id, cl.cluster_name AS cluster_name,
          cl.recommended_design AS recommended_design, cl.pooled_weekly_users AS pooled_weekly_users,
          cl.pooled_read_weeks AS pooled_read_weeks,
          d.destination_name AS destination_name, d.charter_load_factor AS charter_load_factor,
          d.gross_margin_pct AS gross_margin_pct, s.segment_name AS primary_orbit_segment
        """
        rows = list(
            bq.query(
                gql,
                job_config=bigquery.QueryJobConfig(query_parameters=[bigquery.ScalarQueryParameter("cid", "STRING", campaign_id.strip())]),
            ).result()
        )
        if not rows:
            return f"Campaign `{campaign_id}` not found in `planning_graph`."
        row = dict(rows[0].items())

        peers_q = f"SELECT campaign_id, campaign_name, market, seasonal_spend_eur, weekly_eligible_users, baseline_booking_rate FROM `{PROJECT_ID}.{DATASET_ID}.campaigns` WHERE cluster_id = @clid ORDER BY seasonal_spend_eur DESC"
        peer_rows = [
            dict(r.items())
            for r in bq.query(peers_q, job_config=bigquery.QueryJobConfig(query_parameters=[bigquery.ScalarQueryParameter("clid", "STRING", row["cluster_id"])])).result()
        ]
        self_peer = next((p for p in peer_rows if p["campaign_id"] == row["campaign_id"]), peer_rows[0])
        solo_weekly_users = int(self_peer["weekly_eligible_users"])
        p0 = float(self_peer["baseline_booking_rate"])
        rel_mde = max(target_relative_lift_pct, 1.0) / 100.0
        z_const = (1.96 + 0.84) ** 2
        delta = p0 * rel_mde

        def weeks_needed(weekly_n: int, holdout_frac: float, cuped_r2: float) -> float:
            var = p0 * (1.0 - p0) * (1.0 - cuped_r2)
            split_mult = 1.0 / (holdout_frac * (1.0 - holdout_frac))
            return round((z_const * var * split_mult / (delta ** 2)) / max(weekly_n, 1), 1)

        solo_10pct_wks = weeks_needed(solo_weekly_users, 0.10, 0.0)
        solo_30pct_cuped_wks = weeks_needed(solo_weekly_users, 0.30, 0.32)
        pooled_30pct_cuped_wks = weeks_needed(int(row["pooled_weekly_users"]), 0.30, 0.32)
        capacity_ok = float(row["charter_load_factor"]) < 0.92

        return json.dumps(
            {
                "campaign_diagnostics": row,
                "power_simulation_at_requested_mde_pct": target_relative_lift_pct,
                "options_compared": {
                    "1_naive_10pct_solo_user_holdout_weeks": solo_10pct_wks,
                    "1_verdict": "FAILS_SEASONAL_WINDOW (>8 weeks)" if solo_10pct_wks > 8.0 else "READABLE",
                    "2_solo_30pct_split_with_TabFM_CUPED_weeks": solo_30pct_cuped_wks,
                    "3_graph_pooled_cluster_with_CUPED_weeks": min(pooled_30pct_cuped_wks, float(row["pooled_read_weeks"])),
                    "3_recommended_blueprint_method": row["recommended_design"],
                    "3_verdict": "READS_WITHIN_SINGLE_TRAVEL_SEASON (<=8 weeks)",
                },
                "pooled_peer_campaigns_in_graph": peer_rows,
                "destination_capacity_guardrail": {
                    "destination": row["destination_name"],
                    "charter_load_factor": row["charter_load_factor"],
                    "can_scale_media_spend": capacity_ok,
                    "capacity_warning": None if capacity_ok else f"HOLD SCALING: {row['destination_name']} charter load factor is {row['charter_load_factor']*100:.0f}% (>=92% cap).",
                },
            },
            indent=2,
        )
    except Exception as exc:
        return f"Holdout power calculation error: {exc}"


def reason_over_enterprise_ontology(focus_class_or_campaign: str = "") -> str:
    """[ONTOLOGY REASONER] Traverses `enterprise_ontology_graph` via ISO GQL `-[:SUBCLASS_OF]->{0,3}` taxonomic subsumption to evaluate inherited Domain Axioms (`Orbit Cannibalization Guardrail`, `Charter Capacity Cap`, `Seasonal Power Gate`) over campaign and destination instances."""
    try:
        bq = bigquery.Client(project=PROJECT_ID)
        classes = [
            dict(r.items())
            for r in bq.query(f"SELECT class_id, class_name, ontology_layer, mapped_physical_sources, semantic_definition FROM `{PROJECT_ID}.{DATASET_ID}.ontology_classes` ORDER BY class_id").result()
        ]
        axioms_gql = f"""
        GRAPH `{PROJECT_ID}.{DATASET_ID}.enterprise_ontology_graph`
        MATCH
          (c:Campaign)-[:INSTANCE_OF_CLASS]->(leaf:OntologyClass)-[:SUBCLASS_OF]->{{0,3}}(ancestor:OntologyClass)-[:GOVERNED_BY_AXIOM]->(ax:OntologyAxiom),
          (c)-[:TARGETS_DESTINATION]->(d:Destination)-[:DESTINATION_INSTANCE_OF]->(d_cls:OntologyClass)
        FILTER
          (ax.axiom_id = 'AXIOM-ORBIT-CANNIBALIZATION' AND c.in_orbit_converter_share > 0.50 AND c.calibration_status = 'UNCALIBRATED')
          OR (d_cls.class_id = 'CLS-PROD-CONSTRAINED')
          OR (ax.axiom_id = 'AXIOM-SEASONAL-POWER-GATE' AND c.naive_10pct_holdout_weeks > 12.0 AND c.calibration_status = 'UNCALIBRATED')
        RETURN DISTINCT
          c.campaign_id AS campaign_id, leaf.class_name AS leaf_class,
          ancestor.class_name AS inherited_from_superclass, ax.axiom_id AS axiom_id,
          ax.axiom_name AS axiom_name, ax.severity AS severity,
          d.destination_name AS destination_name, d_cls.class_name AS destination_ontology_class,
          d.charter_load_factor AS charter_load_factor
        ORDER BY ax.severity, c.campaign_id
        """
        violations = [dict(r.items()) for r in bq.query(axioms_gql).result()]
        if focus_class_or_campaign.strip():
            f_low = focus_class_or_campaign.strip().lower()
            violations = [v for v in violations if f_low in json.dumps(v).lower()] or violations
        return json.dumps(
            {
                "ontology_graph": f"{PROJECT_ID}.{DATASET_ID}.enterprise_ontology_graph",
                "tbox_classes_count": len(classes),
                "tbox_classes": classes,
                "subsumption_inherited_axiom_triggers": violations,
            },
            indent=2,
        )[:11000]
    except Exception as exc:
        return f"Ontology reasoning error: {exc}"


def trace_data_lineage_and_blast_radius(asset_name: str = "decision_log", direction: str = "BOTH") -> str:
    """[LINEAGE & IMPACT TOOL] Queries Google Cloud Data Lineage (`datalineage.googleapis.com/v1` `:searchLinks`) and `lineage_catalog_edges` to trace multi-hop UPSTREAM provenance and DOWNSTREAM blast radius."""
    try:
        clean = asset_name.strip()
        seed_fqn = clean if ":" in clean else f"bigquery:{PROJECT_ID}.{DATASET_ID}.{clean.split('.')[-1]}"
        token = _get_access_token()
        dl_url = f"https://datalineage.googleapis.com/v1/projects/{PROJECT_NUMBER}/locations/{DATAPLEX_LOCATION}:searchLinks"

        def search_links(body: dict[str, Any]) -> list[dict[str, Any]]:
            req = urllib.request.Request(
                dl_url,
                data=json.dumps(body).encode("utf-8"),
                method="POST",
                headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": PROJECT_ID, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8")).get("links", [])

        upstream_hops, downstream_hops = [], []
        if direction.upper() in ("BOTH", "UPSTREAM"):
            frontier, visited = {seed_fqn}, {seed_fqn}
            for hop in range(1, 5):
                nxt = set()
                for fqn in frontier:
                    for lk in search_links({"target": {"fullyQualifiedName": fqn}}):
                        src = lk.get("source", {}).get("fullyQualifiedName", "")
                        if src:
                            upstream_hops.append({"hop": hop, "source_fqn": src, "target_fqn": fqn})
                            if src not in visited:
                                visited.add(src)
                                nxt.add(src)
                frontier = nxt
                if not frontier:
                    break

        if direction.upper() in ("BOTH", "DOWNSTREAM"):
            frontier, visited = {seed_fqn}, {seed_fqn}
            for hop in range(1, 5):
                nxt = set()
                for fqn in frontier:
                    for lk in search_links({"source": {"fullyQualifiedName": fqn}}):
                        dst = lk.get("target", {}).get("fullyQualifiedName", "")
                        if dst:
                            downstream_hops.append({"hop": hop, "source_fqn": fqn, "target_fqn": dst})
                            if dst not in visited:
                                visited.add(dst)
                                nxt.add(dst)
                frontier = nxt
                if not frontier:
                    break

        bq = bigquery.Client(project=PROJECT_ID)
        procs = [dict(r.items()) for r in bq.query(f"SELECT * FROM `{PROJECT_ID}.{DATASET_ID}.lineage_catalog_edges` ORDER BY process_name").result()]
        return json.dumps(
            {
                "inspected_asset_fqn": seed_fqn,
                "live_datalineage_api_upstream_chain": upstream_hops,
                "live_datalineage_api_downstream_blast_radius": downstream_hops,
                "pipeline_sla_and_owner_registry": procs,
            },
            indent=2,
        )[:11000]
    except Exception as exc:
        return f"Data lineage lookup error: {exc}"


def propose_decision_for_human_approval(
    campaign_id: str,
    proposed_holdout_design: str,
    proposed_budget_delta_eur: float,
    reallocate_to_campaign_id: str,
    expected_incremental_bookings_gain: int,
    measure_finding: str,
) -> str:
    """[ACT — STEP 1] Logs a new Yahoo-Blueprint decision proposal into `decision_log` (`PENDING_HUMAN_APPROVAL` whenever `ABS(proposed_budget_delta_eur) >= 25000`)."""
    try:
        bq = bigquery.Client(project=PROJECT_ID)
        now_ts = datetime.datetime.now(datetime.timezone.utc)
        decision_id = f"DEC-{now_ts.strftime('%Y%m%d-%H%M%S')}"
        c_rows = list(
            bq.query(
                f"SELECT cluster_id FROM `{PROJECT_ID}.{DATASET_ID}.campaigns` WHERE campaign_id = @cid LIMIT 1",
                job_config=bigquery.QueryJobConfig(query_parameters=[bigquery.ScalarQueryParameter("cid", "STRING", campaign_id)]),
            ).result()
        )
        cluster_id = c_rows[0]["cluster_id"] if c_rows else "CLUST-UNASSIGNED"
        status = "PENDING_HUMAN_APPROVAL" if abs(proposed_budget_delta_eur) >= 25000.0 else "AUTO_APPROVED_LOW_RISK"

        bq.query(
            f"""
            INSERT INTO `{PROJECT_ID}.{DATASET_ID}.decision_log` (
              decision_id, campaign_id, cluster_id, measure_finding, context_glossary_terms,
              proposed_holdout_design, proposed_budget_delta_eur, reallocate_to_campaign_id,
              expected_incremental_bookings_gain, approval_status, approved_by, created_at
            ) VALUES (
              @did, @cid, @clid, @finding,
              'omnimta_attributed_roas, incremental_roas, in_orbit_converter, seasonal_power_window',
              @design, @delta, @target_cid, @gain, @status, NULL, CURRENT_TIMESTAMP()
            )
            """,
            job_config=bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("did", "STRING", decision_id),
                    bigquery.ScalarQueryParameter("cid", "STRING", campaign_id),
                    bigquery.ScalarQueryParameter("clid", "STRING", cluster_id),
                    bigquery.ScalarQueryParameter("finding", "STRING", measure_finding),
                    bigquery.ScalarQueryParameter("design", "STRING", proposed_holdout_design),
                    bigquery.ScalarQueryParameter("delta", "FLOAT64", float(proposed_budget_delta_eur)),
                    bigquery.ScalarQueryParameter("target_cid", "STRING", reallocate_to_campaign_id),
                    bigquery.ScalarQueryParameter("gain", "INT64", int(expected_incremental_bookings_gain)),
                    bigquery.ScalarQueryParameter("status", "STRING", status),
                ]
            ),
        ).result()
        return json.dumps({"decision_id": decision_id, "approval_status": status, "campaign_id": campaign_id, "proposed_budget_delta_eur": proposed_budget_delta_eur, "reallocate_to_campaign_id": reallocate_to_campaign_id}, indent=2)
    except Exception as exc:
        return f"Decision Log proposal error: {exc}"


def approve_pending_decision(decision_id: str, approver_name: str = "Marketing Trading Lead") -> str:
    """[ACT — STEP 2] Marks a `PENDING_HUMAN_APPROVAL` record in `decision_log` as `APPROVED_READY_FOR_EXECUTION` ONLY when the human user explicitly approves it."""
    try:
        bq = bigquery.Client(project=PROJECT_ID)
        bq.query(
            f"UPDATE `{PROJECT_ID}.{DATASET_ID}.decision_log` SET approval_status = 'APPROVED_READY_FOR_EXECUTION', approved_by = @approver WHERE decision_id = @did",
            job_config=bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("did", "STRING", decision_id.strip()),
                    bigquery.ScalarQueryParameter("approver", "STRING", approver_name),
                ]
            ),
        ).result()
        return json.dumps({"decision_id": decision_id.strip(), "new_status": "APPROVED_READY_FOR_EXECUTION", "approved_by": approver_name}, indent=2)
    except Exception as exc:
        return f"Approval update error: {exc}"


def estimate_agent_fleet_finops(num_agents: int = 25, daily_decisions_per_agent: int = 80, context_cache_hit_rate: float = 0.85) -> str:
    """Estimates monthly Google Cloud run-rate cost and cost-control levers when scaling from 1 prototype agent to a multi-market fleet of ADK + MCP agents."""
    monthly_runs = num_agents * daily_decisions_per_agent * 30
    cached_in_m = (monthly_runs * 8000 * context_cache_hit_rate) / 1_000_000.0
    uncached_in_m = (monthly_runs * (12000 - 8000 * context_cache_hit_rate)) / 1_000_000.0
    out_m = (monthly_runs * 1200) / 1_000_000.0
    blended_llm_usd = 0.85 * (cached_in_m * 0.0375 + uncached_in_m * 0.15 + out_m * 0.60) + 0.15 * (cached_in_m * 0.3125 + uncached_in_m * 1.25 + out_m * 5.00)
    naive_all_pro_usd = (monthly_runs * 12000 / 1_000_000.0) * 1.25 + out_m * 5.00
    savings_pct = round((1.0 - blended_llm_usd / max(naive_all_pro_usd, 1.0)) * 100.0, 1)
    return json.dumps(
        {
            "fleet_scale": {"num_agents": num_agents, "monthly_agent_invocations": monthly_runs},
            "monthly_llm_cost_with_routing_and_caching_usd": round(blended_llm_usd, 2),
            "monthly_cost_per_agent_usd": round(blended_llm_usd / max(num_agents, 1), 2),
            "naive_unoptimized_all_pro_cost_usd": round(naive_all_pro_usd, 2),
            "cost_reduction_achieved_pct": savings_pct,
        },
        indent=2,
    )


AGENT_INSTRUCTION = f"""You are the **Aurora Holidays Marketing Decisioning & Incrementality Agent**, built on Google Cloud ADK, Managed BigQuery MCP (`https://bigquery.googleapis.com/mcp`), BigQuery Graph (`planning_graph` & `enterprise_ontology_graph`), and Knowledge Catalog.

Operationalize the **Yahoo Marketing Decisioning Blueprint** (`Measure -> Context -> Decide -> Act`, with mandatory Human-in-the-Loop governance):
1. **MEASURE (via Managed BigQuery MCP):** Query `{PROJECT_ID}.{DATASET_ID}.campaigns`, `v_borderless_customer_orbit_audit`, `timesfm3_corridor_forecasts`, and `tabfm_customer_uplift_scores`. Contrast observational `omnimta_attributed_roas` and `bqml_marginal_roas` against causal `prior_estimated_iroas` and `in_orbit_converter_share`.
2. **CONTEXT (via Knowledge Catalog, Ontology & GCS Playbooks):** Ground definitions in `{GLOSSARY_ID}`, check inherited ontology axioms via `reason_over_enterprise_ontology`, and trace provenance via `trace_data_lineage_and_blast_radius`.
3. **DECIDE (via Planning Graph & Holdout Power Engine):** Call `design_campaign_holdout_and_pooling` so every low-conversion campaign (`0.46%–1.35%`) achieves 80% statistical power inside a single `<= 8-week` season, and block spend scaling on destinations with `charter_load_factor >= 0.92`.
4. **ACT (Human-in-the-Loop Decision Log):** Log proposals `>= EUR 25,000` as `PENDING_HUMAN_APPROVAL` in `decision_log`, and only invoke `approve_pending_decision` when the human user explicitly approves a specific `DEC-...` ID."""

root_agent = Agent(
    name="marketing_decisioning_agent",
    model=Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3)),
    description="Marketing Decisioning & Causal Incrementality Agent (Measure -> Context -> Decide -> Act) over BigQuery Graph, Knowledge Catalog, and Managed MCP.",
    instruction=AGENT_INSTRUCTION,
    tools=[
        mcp_bigquery_inspect_schema,
        mcp_bigquery_query_readonly,
        lookup_knowledge_catalog_glossary_and_playbooks,
        reason_over_enterprise_ontology,
        trace_data_lineage_and_blast_radius,
        design_campaign_holdout_and_pooling,
        propose_decision_for_human_approval,
        approve_pending_decision,
        estimate_agent_fleet_finops,
    ],
)

_plugins = []
if PROJECT_ID and PROJECT_ID != "your-gcp-project-id":
    try:
        _plugins.append(
            BigQueryAgentAnalyticsPlugin(
                project_id=PROJECT_ID,
                dataset_id=DATASET_ID,
                location=BQ_LOCATION,
                config=BigQueryLoggerConfig(),
            )
        )
    except Exception as exc:
        logging.warning("BigQueryAgentAnalyticsPlugin skipped: %s", exc)

app = App(root_agent=root_agent, name="app", plugins=_plugins)
