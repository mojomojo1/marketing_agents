-- ============================================================================
-- MARKETING INCREMENTALITY, BORDERLESS LAKEHOUSE & PLANNING GRAPH WORKBOOK
-- Replace `YOUR_PROJECT_ID` and `marketing_incrementality_hub` (or run via
-- `scripts/01_provision_lakehouse_and_bq.sh` which substitutes `.env` values).
-- ============================================================================

-- ----------------------------------------------------------------------------
-- DEMO 1: BORDERLESS LAKEHOUSE — ZERO-COPY ORBIT AUDIT
-- Joins native BigQuery GA4 touchpoints with external Adobe Analytics sessions
-- and Snowflake CRM loyalty profiles via BigLake WITHOUT moving data.
-- ----------------------------------------------------------------------------
WITH channel_orbit_rollup AS (
  SELECT
    channel,
    COUNT(*) AS attributed_sessions,
    COUNTIF(booked_within_14d) AS total_bookings,
    COUNTIF(booked_within_14d AND is_already_in_customer_orbit) AS in_orbit_bookings,
    COUNTIF(booked_within_14d AND coupon_search_exit_intent) AS checkout_voucher_hunt_bookings,
    ROUND(SUM(booking_revenue_eur), 0) AS booking_revenue_eur
  FROM `YOUR_PROJECT_ID.marketing_incrementality_hub.v_borderless_customer_orbit_audit`
  WHERE exposed_to_paid_media = TRUE
  GROUP BY channel
)
SELECT
  channel,
  attributed_sessions,
  total_bookings,
  in_orbit_bookings,
  ROUND(SAFE_DIVIDE(in_orbit_bookings, total_bookings) * 100, 1) AS pct_converters_already_in_orbit,
  checkout_voucher_hunt_bookings,
  booking_revenue_eur
FROM channel_orbit_rollup
ORDER BY pct_converters_already_in_orbit DESC;


-- ----------------------------------------------------------------------------
-- DEMO 2: UNSTRUCTURED SOP PLAYBOOKS IN GCS + AI.GENERATE EXTRACTION
-- ----------------------------------------------------------------------------
SELECT
  document_name,
  doc_title,
  core_governance_rule,
  key_threshold
FROM `YOUR_PROJECT_ID.marketing_incrementality_hub.playbook_extracted_rules`
ORDER BY document_name;


-- ----------------------------------------------------------------------------
-- DEMO 3: BIGQUERY PLANNING GRAPH — CAMPAIGN POOLING FOR IN-SEASON POWER
-- Finds uncalibrated campaigns where a naive 1-in-10 holdout takes >12 weeks
-- and pools them into <=5.2 week seasonal clusters while checking seat capacity.
-- ----------------------------------------------------------------------------
GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.planning_graph`
MATCH
  (c:Campaign {calibration_status: 'UNCALIBRATED'})-[:POOLED_INTO_CLUSTER]->(cl:ExperimentCluster),
  (c)-[:TARGETS_DESTINATION]->(d:Destination),
  (c)-[:ATTRACTS_SEGMENT]->(s:OrbitSegment)
FILTER c.naive_10pct_holdout_weeks > 12.0
RETURN DISTINCT
  c.campaign_id,
  c.channel,
  d.destination_name,
  s.orbit_tier,
  c.omnimta_attributed_roas AS aROAS,
  c.prior_estimated_iroas AS est_iROAS,
  c.naive_10pct_holdout_weeks AS solo_10pct_weeks_FAILS,
  cl.cluster_name AS pooled_experiment_cluster,
  cl.recommended_design,
  cl.pooled_read_weeks AS pooled_weeks_IN_SEASON,
  d.charter_load_factor
ORDER BY solo_10pct_weeks_FAILS DESC;


-- ----------------------------------------------------------------------------
-- DEMO 4: TIMESFM 3.0 WITH WEATHER & SCHOOL HOLIDAY COVARIATES
-- ----------------------------------------------------------------------------
SELECT
  corridor,
  DATE(booking_date) AS forecast_date,
  ROUND(package_bookings.value, 1) AS predicted_package_bookings,
  ROUND(package_bookings.prediction_interval_lower_bound, 1) AS ci_95_lower,
  ROUND(package_bookings.prediction_interval_upper_bound, 1) AS ci_95_upper
FROM `YOUR_PROJECT_ID.marketing_incrementality_hub.timesfm3_corridor_forecasts`
WHERE time_series_type = 'forecast'
ORDER BY corridor, forecast_date
LIMIT 30;


-- ----------------------------------------------------------------------------
-- DEMO 5: TABFM ZERO-SHOT PROPENSITY & UPLIFT SCORING (AI.PREDICT)
-- ----------------------------------------------------------------------------
SELECT
  loyalty_tier,
  exposed_to_discovery_media,
  exposed_to_affiliate_voucher,
  COUNT(*) AS customers_scored,
  ROUND(AVG(
    (SELECT p.prob FROM UNNEST(predicted_booked_holiday_probs) AS p WHERE p.label = TRUE)
  ) * 100, 2) AS avg_tabfm_booking_prob_pct,
  ROUND(AVG(CAST(actual_booked_holiday AS INT64)) * 100, 2) AS actual_observed_booking_rate_pct
FROM `YOUR_PROJECT_ID.marketing_incrementality_hub.tabfm_customer_uplift_scores`
GROUP BY loyalty_tier, exposed_to_discovery_media, exposed_to_affiliate_voucher
ORDER BY avg_tabfm_booking_prob_pct DESC;


-- ----------------------------------------------------------------------------
-- DEMO 6: ENTERPRISE ONTOLOGY SUBSUMPTION & INHERITED AXIOM REASONING (ISO GQL)
-- Traverses `-[:SUBCLASS_OF]->{0,3}` so rules defined once on superclasses
-- (`LowerFunnelDemandCapture`, `CapacityConstrainedCharter`) govern leaf campaigns.
-- ----------------------------------------------------------------------------
GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.enterprise_ontology_graph`
MATCH
  (c:Campaign)-[:INSTANCE_OF_CLASS]->(leaf:OntologyClass)-[:SUBCLASS_OF]->{0,3}(ancestor:OntologyClass)-[:GOVERNED_BY_AXIOM]->(ax:OntologyAxiom),
  (c)-[:TARGETS_DESTINATION]->(d:Destination)-[:DESTINATION_INSTANCE_OF]->(d_cls:OntologyClass)
FILTER
  (ax.axiom_id = 'AXIOM-ORBIT-CANNIBALIZATION' AND c.in_orbit_converter_share > 0.50 AND c.calibration_status = 'UNCALIBRATED')
  OR (ax.axiom_id = 'AXIOM-SEASONAL-POWER-GATE' AND c.naive_10pct_holdout_weeks > 8.0 AND c.calibration_status = 'UNCALIBRATED')
RETURN DISTINCT
  c.campaign_id,
  leaf.class_name AS leaf_ontology_class,
  ancestor.class_name AS inherited_from_superclass,
  ax.axiom_name AS triggered_ontology_axiom,
  ax.severity,
  d.destination_name,
  d_cls.class_name AS destination_capacity_class,
  d.charter_load_factor
ORDER BY ax.severity, c.campaign_id;
