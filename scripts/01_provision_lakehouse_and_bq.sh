#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
[[ -f "${BASE_DIR}/.env" ]] && set -a && source "${BASE_DIR}/.env" && set +a

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env or environment}"
BQ_LOCATION="${BQ_LOCATION:-US}"
CONN_LOC="$(echo "${BQ_LOCATION}" | tr '[:upper:]' '[:lower:]')"
BQ_DATASET="${BQ_DATASET:-marketing_incrementality_hub}"
BIGLAKE_CONNECTION_ID="${BIGLAKE_CONNECTION_ID:-vertexai_connection}"
GCS_BUCKET="${GCS_BUCKET:-${PROJECT_ID}-marketing-lakehouse}"
GEN_DIR="${BASE_DIR}/data/generated"
LH_DIR="${BASE_DIR}/data/borderless_lakehouse"

echo "=== 1. Ensuring GCS Bucket gs://${GCS_BUCKET} &Uploading Lakehouse + SOP Docs ==="
gcloud storage buckets describe "gs://${GCS_BUCKET}" --project="${PROJECT_ID}" >/dev/null 2>&1 || \
  gcloud storage buckets create "gs://${GCS_BUCKET}" --project="${PROJECT_ID}" --location="${BQ_LOCATION}" --uniform-bucket-level-access

gcloud storage cp "${LH_DIR}/adobe_sessions/sessions.jsonl" "gs://${GCS_BUCKET}/borderless_lakehouse/adobe_sessions/sessions.jsonl" --project="${PROJECT_ID}"
gcloud storage cp "${LH_DIR}/snowflake_crm_profiles/profiles.jsonl" "gs://${GCS_BUCKET}/borderless_lakehouse/snowflake_crm_profiles/profiles.jsonl" --project="${PROJECT_ID}"
gcloud storage cp "${BASE_DIR}/docs/playbooks/"*.md "gs://${GCS_BUCKET}/unstructured_docs/" --project="${PROJECT_ID}"

echo "=== 2. Ensuring BigQuery Dataset & BigLake/Vertex AI Connection ==="
bq --location="${BQ_LOCATION}" mk -d --force \
  --description="Marketing Incrementality, Borderless Lakehouse, Ontology & Planning Graph Hub" \
  "${PROJECT_ID}:${BQ_DATASET}" 2>/dev/null || true

bq show --connection --project_id="${PROJECT_ID}" --location="${CONN_LOC}" "${BIGLAKE_CONNECTION_ID}" >/dev/null 2>&1 || \
  bq mk --connection --connection_type=CLOUD_RESOURCE --project_id="${PROJECT_ID}" --location="${CONN_LOC}" "${BIGLAKE_CONNECTION_ID}"

CONN_SA="$(bq show --format=json --connection --project_id="${PROJECT_ID}" --location="${CONN_LOC}" "${BIGLAKE_CONNECTION_ID}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["cloudResource"]["serviceAccountId"])')"
gcloud projects add-iam-policy-binding "${PROJECT_ID}" --member="serviceAccount:${CONN_SA}" --role="roles/storage.objectViewer" --quiet >/dev/null
gcloud projects add-iam-policy-binding "${PROJECT_ID}" --member="serviceAccount:${CONN_SA}" --role="roles/aiplatform.user" --quiet >/dev/null

echo "=== 3. Loading Core Relational, Time-Series & Uplift Tables ==="
for tbl in campaigns destinations orbit_segments experiment_clusters holdout_designs ga4_touchpoints customer_uplift_train customer_uplift_score edge_campaign_destination edge_campaign_segment edge_campaign_cluster edge_campaign_decision daily_bookings_weather_ts decision_log; do
  bq load --project_id="${PROJECT_ID}" --location="${BQ_LOCATION}" --replace --source_format=NEWLINE_DELIMITED_JSON --autodetect \
    "${BQ_DATASET}.${tbl}" "${GEN_DIR}/${tbl}.jsonl"
done

echo "=== 4. Provisioning BigLake Tables, Customer Orbit View & Property Graphs ==="
bq query --project_id="${PROJECT_ID}" --location="${BQ_LOCATION}" --use_legacy_sql=false << EOSQL
CREATE OR REPLACE EXTERNAL TABLE \`${PROJECT_ID}.${BQ_DATASET}.adobe_session_events_biglake\`
WITH CONNECTION \`${CONN_LOC}.${BIGLAKE_CONNECTION_ID}\`
OPTIONS (
  format = 'JSON',
  uris = ['gs://${GCS_BUCKET}/borderless_lakehouse/adobe_sessions/*.jsonl'],
  description = 'Zero-copy BigLake external table over Adobe Analytics session-level events.'
);

CREATE OR REPLACE EXTERNAL TABLE \`${PROJECT_ID}.${BQ_DATASET}.snowflake_crm_profiles_biglake\`
WITH CONNECTION \`${CONN_LOC}.${BIGLAKE_CONNECTION_ID}\`
OPTIONS (
  format = 'JSON',
  uris = ['gs://${GCS_BUCKET}/borderless_lakehouse/snowflake_crm_profiles/*.jsonl'],
  description = 'Zero-copy BigLake federated table over Snowflake CRM loyalty & household profiles.'
);

CREATE OR REPLACE EXTERNAL TABLE \`${PROJECT_ID}.${BQ_DATASET}.unstructured_playbooks_obj\`
WITH CONNECTION \`${CONN_LOC}.${BIGLAKE_CONNECTION_ID}\`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/unstructured_docs/*.md']
);

CREATE OR REPLACE VIEW \`${PROJECT_ID}.${BQ_DATASET}.v_borderless_customer_orbit_audit\` AS
SELECT
  g.event_id,
  g.customer_id,
  g.campaign_id,
  c.campaign_name,
  c.channel,
  c.market,
  g.destination_id,
  crm.loyalty_tier,
  crm.lifetime_package_bookings,
  crm.newsletter_active,
  adb.mobile_app_opens_pre14d,
  adb.resort_shortlist_saves_pre14d,
  adb.checkout_step_pre_click,
  adb.coupon_search_exit_intent,
  (crm.lifetime_package_bookings >= 2 OR adb.mobile_app_opens_pre14d >= 3 OR adb.resort_shortlist_saves_pre14d >= 1) AS is_already_in_customer_orbit,
  g.exposed_to_paid_media,
  g.omnimta_credit_weight,
  g.booked_within_14d,
  g.booking_revenue_eur
FROM \`${PROJECT_ID}.${BQ_DATASET}.ga4_touchpoints\` AS g
INNER JOIN \`${PROJECT_ID}.${BQ_DATASET}.campaigns\` AS c ON g.campaign_id = c.campaign_id
INNER JOIN \`${PROJECT_ID}.${BQ_DATASET}.adobe_session_events_biglake\` AS adb ON g.customer_id = adb.customer_id
INNER JOIN \`${PROJECT_ID}.${BQ_DATASET}.snowflake_crm_profiles_biglake\` AS crm ON g.customer_id = crm.customer_id;

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.raw_partner_mta_feed\` AS
SELECT
  CONCAT(c.campaign_id, '-W', CAST(w AS STRING)) AS rec_id,
  DATE_SUB(DATE '2026-11-22', INTERVAL w WEEK) AS rpt_wk_dt,
  c.campaign_id AS cmp_cd,
  c.market AS mkt_iso2,
  c.partner_name AS ptnr_vndr_nm,
  REPLACE(c.destination_id, 'DEST-', '') AS dest_iata_cd,
  ROUND(c.seasonal_spend_eur / 8.0 * (0.92 + 0.03 * MOD(w, 5)), 2) AS spnd_eur_val,
  ROUND(c.omnimta_attributed_roas * (0.96 + 0.02 * MOD(w, 4)), 2) AS mta_aroas_val,
  ROUND(c.bqml_marginal_roas * (0.97 + 0.015 * MOD(w, 4)), 2) AS bqml_mroas_val,
  c.prior_estimated_iroas AS est_iroas_val,
  c.calibration_lambda AS lmbd_cal_fctr,
  ROUND(c.in_orbit_converter_share * 100.0, 1) AS orb_14d_sh_pct,
  c.naive_10pct_holdout_weeks AS pwr_10p_hld_wks,
  c.recommended_cluster_read_weeks AS pwr_pool_wks,
  ROUND(d.charter_load_factor * 100.0, 1) AS chtr_lf_pct,
  c.calibration_status AS cal_stat_cd
FROM \`${PROJECT_ID}.${BQ_DATASET}.campaigns\` AS c
INNER JOIN \`${PROJECT_ID}.${BQ_DATASET}.destinations\` AS d ON c.destination_id = d.destination_id
CROSS JOIN UNNEST(GENERATE_ARRAY(1, 10)) AS w;

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.graph_travellers\` AS
SELECT DISTINCT
  customer_id, market AS home_market, loyalty_tier, lifetime_package_bookings,
  mobile_app_opens_pre14d, coupon_search_exit_intent,
  IF(is_already_in_customer_orbit, 'IN_CUSTOMER_ORBIT', 'NET_NEW_TRAVELLER') AS orbit_status
FROM \`${PROJECT_ID}.${BQ_DATASET}.v_borderless_customer_orbit_audit\`
WHERE booked_within_14d = TRUE;

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.graph_preclick_shortlists\` AS
SELECT
  CONCAT('SL-', event_id) AS shortlist_id, customer_id, destination_id,
  resort_shortlist_saves_pre14d AS shortlist_saves_pre14d, checkout_step_pre_click
FROM \`${PROJECT_ID}.${BQ_DATASET}.v_borderless_customer_orbit_audit\`
WHERE booked_within_14d = TRUE AND is_already_in_customer_orbit = TRUE AND resort_shortlist_saves_pre14d >= 1;

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.graph_paid_bookings\` AS
SELECT
  CONCAT('BK-', event_id) AS booking_edge_id, customer_id, campaign_id, omnimta_credit_weight, booking_revenue_eur
FROM \`${PROJECT_ID}.${BQ_DATASET}.v_borderless_customer_orbit_audit\`
WHERE booked_within_14d = TRUE AND exposed_to_paid_media = TRUE;

CREATE OR REPLACE PROPERTY GRAPH \`${PROJECT_ID}.${BQ_DATASET}.planning_graph\`
  NODE TABLES (
    \`${PROJECT_ID}.${BQ_DATASET}.campaigns\` AS Campaign KEY (campaign_id) DEFAULT LABEL
      PROPERTIES (campaign_id, campaign_name, market, channel, partner_name, seasonal_spend_eur, omnimta_attributed_roas, bqml_marginal_roas, prior_estimated_iroas, calibration_lambda, in_orbit_converter_share, naive_10pct_holdout_weeks, recommended_cluster_read_weeks, calibration_status),
    \`${PROJECT_ID}.${BQ_DATASET}.destinations\` AS Destination KEY (destination_id) DEFAULT LABEL
      PROPERTIES (destination_id, destination_name, corridor, avg_booking_eur, gross_margin_pct, charter_load_factor),
    \`${PROJECT_ID}.${BQ_DATASET}.orbit_segments\` AS OrbitSegment KEY (segment_id) DEFAULT LABEL
      PROPERTIES (segment_id, segment_name, orbit_tier, baseline_booking_prob, organic_self_convert_share),
    \`${PROJECT_ID}.${BQ_DATASET}.experiment_clusters\` AS ExperimentCluster KEY (cluster_id) DEFAULT LABEL
      PROPERTIES (cluster_id, cluster_name, recommended_design, pooled_weekly_users, pooled_read_weeks, target_mde_rel),
    \`${PROJECT_ID}.${BQ_DATASET}.decision_log\` AS DecisionRecord KEY (decision_id) DEFAULT LABEL
      PROPERTIES (decision_id, proposed_holdout_design, proposed_budget_delta_eur, reallocate_to_campaign_id, expected_incremental_bookings_gain, approval_status, approved_by)
  )
  EDGE TABLES (
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_destination\` AS TARGETS_DESTINATION KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (destination_id) REFERENCES Destination (destination_id) DEFAULT LABEL PROPERTIES (spend_share),
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_segment\` AS ATTRACTS_SEGMENT KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (segment_id) REFERENCES OrbitSegment (segment_id) DEFAULT LABEL PROPERTIES (converter_overlap_share),
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_cluster\` AS POOLED_INTO_CLUSTER KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (cluster_id) REFERENCES ExperimentCluster (cluster_id) DEFAULT LABEL PROPERTIES (pooling_similarity_score),
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_decision\` AS HAS_DECISION KEY (decision_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (decision_id) REFERENCES DecisionRecord (decision_id) DEFAULT LABEL PROPERTIES (approval_status)
  );

CREATE OR REPLACE PROPERTY GRAPH \`${PROJECT_ID}.${BQ_DATASET}.customer_orbit_graph\`
  NODE TABLES (
    \`${PROJECT_ID}.${BQ_DATASET}.graph_travellers\` AS Traveller KEY (customer_id) LABEL Traveller
      PROPERTIES (customer_id, home_market, loyalty_tier, lifetime_package_bookings, mobile_app_opens_pre14d, coupon_search_exit_intent, orbit_status),
    \`${PROJECT_ID}.${BQ_DATASET}.campaigns\` AS Campaign KEY (campaign_id) LABEL Campaign
      PROPERTIES (campaign_id, campaign_name, channel, partner_name, seasonal_spend_eur, omnimta_attributed_roas, prior_estimated_iroas, calibration_lambda, in_orbit_converter_share, calibration_status),
    \`${PROJECT_ID}.${BQ_DATASET}.destinations\` AS Destination KEY (destination_id) LABEL Destination
      PROPERTIES (destination_id, destination_name, corridor, avg_booking_eur, charter_load_factor),
    \`${PROJECT_ID}.${BQ_DATASET}.experiment_clusters\` AS ExperimentCluster KEY (cluster_id) LABEL ExperimentCluster
      PROPERTIES (cluster_id, cluster_name, recommended_design, pooled_read_weeks)
  )
  EDGE TABLES (
    \`${PROJECT_ID}.${BQ_DATASET}.graph_preclick_shortlists\` AS SHORTLISTED_PRE_CLICK KEY (shortlist_id) SOURCE KEY (customer_id) REFERENCES Traveller (customer_id) DESTINATION KEY (destination_id) REFERENCES Destination (destination_id) LABEL SHORTLISTED_PRE_CLICK PROPERTIES (shortlist_saves_pre14d, checkout_step_pre_click),
    \`${PROJECT_ID}.${BQ_DATASET}.graph_paid_bookings\` AS BOOKED_VIA_CAMPAIGN KEY (booking_edge_id) SOURCE KEY (customer_id) REFERENCES Traveller (customer_id) DESTINATION KEY (campaign_id) REFERENCES Campaign (campaign_id) LABEL BOOKED_VIA_CAMPAIGN PROPERTIES (omnimta_credit_weight, booking_revenue_eur),
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_destination\` AS TARGETS_DESTINATION KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (destination_id) REFERENCES Destination (destination_id) LABEL TARGETS_DESTINATION PROPERTIES (spend_share),
    \`${PROJECT_ID}.${BQ_DATASET}.edge_campaign_cluster\` AS POOLED_INTO_CLUSTER KEY (edge_id) SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id) DESTINATION KEY (cluster_id) REFERENCES ExperimentCluster (cluster_id) LABEL POOLED_INTO_CLUSTER PROPERTIES (pooling_similarity_score)
  );
EOSQL

echo "=== 5. Running AI.GENERATE over GCS Playbooks, TimesFM 3.0 Forecast, TabFM & BQML ==="
bq query --project_id="${PROJECT_ID}" --location="${BQ_LOCATION}" --use_legacy_sql=false << EOSQL
CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.playbook_extracted_rules\` AS
SELECT
  REGEXP_EXTRACT(uri, r'([^/]+)$') AS document_name,
  uri,
  size AS size_bytes,
  AI.GENERATE(
    ('Extract the SOP title, core marketing/experimentation governance rule in 2 sentences, and the numeric threshold or target KPI mentioned in this document: ', OBJ.GET_ACCESS_URL(ref, 'r')),
    connection_id => '${PROJECT_ID}.${CONN_LOC}.${BIGLAKE_CONNECTION_ID}',
    output_schema => 'doc_title STRING, core_governance_rule STRING, key_threshold STRING'
  ).*
FROM \`${PROJECT_ID}.${BQ_DATASET}.unstructured_playbooks_obj\`;

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.timesfm3_corridor_forecasts\` AS
SELECT *
FROM AI.FORECAST(
  (SELECT booking_date, corridor, package_bookings, organic_app_searches, northern_eu_rain_mm, origin_temp_anomaly_c, is_weekend_int, is_school_holiday_int FROM \`${PROJECT_ID}.${BQ_DATASET}.daily_bookings_weather_ts\`),
  MODEL => 'TimesFM 3.0',
  TIMESTAMP_COL => 'booking_date',
  ID_COLS => ['corridor'],
  TARGET_COLS => ['package_bookings'],
  PAST_COVARIATE_COLS => ['organic_app_searches'],
  FUTURE_COVARIATE_COLS => ['northern_eu_rain_mm', 'origin_temp_anomaly_c', 'is_weekend_int', 'is_school_holiday_int']
);

CREATE OR REPLACE TABLE \`${PROJECT_ID}.${BQ_DATASET}.tabfm_customer_uplift_scores\` AS
WITH train_clean AS (
  SELECT home_market, loyalty_tier, lifetime_package_bookings, mobile_app_opens_pre14d, resort_shortlist_saves_pre14d, checkout_step_pre_click, rain_anomaly_origin_mm, exposed_to_discovery_media, exposed_to_affiliate_voucher, booked_holiday
  FROM \`${PROJECT_ID}.${BQ_DATASET}.customer_uplift_train\`
),
score_clean AS (
  SELECT customer_id, home_market, loyalty_tier, lifetime_package_bookings, mobile_app_opens_pre14d, resort_shortlist_saves_pre14d, checkout_step_pre_click, rain_anomaly_origin_mm, exposed_to_discovery_media, exposed_to_affiliate_voucher, booked_holiday AS actual_booked_holiday
  FROM \`${PROJECT_ID}.${BQ_DATASET}.customer_uplift_score\`
)
SELECT *
FROM AI.PREDICT(TABLE train_clean, TABLE score_clean, label_col => 'booked_holiday');

CREATE OR REPLACE MODEL \`${PROJECT_ID}.${BQ_DATASET}.bqml_propensity_model\`
OPTIONS(model_type = 'LOGISTIC_REG', input_label_cols = ['booked_holiday']) AS
SELECT home_market, loyalty_tier, lifetime_package_bookings, mobile_app_opens_pre14d, resort_shortlist_saves_pre14d, checkout_step_pre_click, rain_anomaly_origin_mm, exposed_to_discovery_media, exposed_to_affiliate_voucher, booked_holiday
FROM \`${PROJECT_ID}.${BQ_DATASET}.customer_uplift_train\`;
EOSQL

echo "=== BigQuery Hub, BigLake, Property Graphs, TimesFM 3.0, TabFM & BQML Ready! ==="
