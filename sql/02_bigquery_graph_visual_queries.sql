-- ============================================================================
-- BIGQUERY PROPERTY GRAPH CREATION & VISUALIZATION WORKBOOK
-- Reference: https://cloud.google.com/bigquery/docs/graph-create
-- Run any `GRAPH ... RETURN TO_JSON(path)` query below in BigQuery Studio, then
-- click the **"Graph"** tab in Query Results to explore interactive topologies!
-- ============================================================================

-- 1. Create the Customer Orbit Property Graph (< 2s DDL, zero data movement)
CREATE OR REPLACE PROPERTY GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.customer_orbit_graph`
  NODE TABLES (
    `YOUR_PROJECT_ID.marketing_incrementality_hub.graph_travellers` AS Traveller
      KEY (customer_id)
      LABEL Traveller
      PROPERTIES (
        customer_id, home_market, loyalty_tier, lifetime_package_bookings,
        mobile_app_opens_pre14d, coupon_search_exit_intent, orbit_status
      ),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.campaigns` AS Campaign
      KEY (campaign_id)
      LABEL Campaign
      PROPERTIES (
        campaign_id, campaign_name, channel, partner_name, seasonal_spend_eur,
        omnimta_attributed_roas, prior_estimated_iroas, calibration_lambda,
        in_orbit_converter_share, calibration_status
      ),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.destinations` AS Destination
      KEY (destination_id)
      LABEL Destination
      PROPERTIES (
        destination_id, destination_name, corridor, avg_booking_eur, charter_load_factor
      ),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.experiment_clusters` AS ExperimentCluster
      KEY (cluster_id)
      LABEL ExperimentCluster
      PROPERTIES (
        cluster_id, cluster_name, recommended_design, pooled_read_weeks
      )
  )
  EDGE TABLES (
    `YOUR_PROJECT_ID.marketing_incrementality_hub.graph_preclick_shortlists` AS SHORTLISTED_PRE_CLICK
      KEY (shortlist_id)
      SOURCE KEY (customer_id) REFERENCES Traveller (customer_id)
      DESTINATION KEY (destination_id) REFERENCES Destination (destination_id)
      LABEL SHORTLISTED_PRE_CLICK
      PROPERTIES (shortlist_saves_pre14d, checkout_step_pre_click),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.graph_paid_bookings` AS BOOKED_VIA_CAMPAIGN
      KEY (booking_edge_id)
      SOURCE KEY (customer_id) REFERENCES Traveller (customer_id)
      DESTINATION KEY (campaign_id) REFERENCES Campaign (campaign_id)
      LABEL BOOKED_VIA_CAMPAIGN
      PROPERTIES (omnimta_credit_weight, booking_revenue_eur),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.edge_campaign_destination` AS TARGETS_DESTINATION
      KEY (edge_id)
      SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id)
      DESTINATION KEY (destination_id) REFERENCES Destination (destination_id)
      LABEL TARGETS_DESTINATION
      PROPERTIES (spend_share),
    `YOUR_PROJECT_ID.marketing_incrementality_hub.edge_campaign_cluster` AS POOLED_INTO_CLUSTER
      KEY (edge_id)
      SOURCE KEY (campaign_id) REFERENCES Campaign (campaign_id)
      DESTINATION KEY (cluster_id) REFERENCES ExperimentCluster (cluster_id)
      LABEL POOLED_INTO_CLUSTER
      PROPERTIES (pooling_similarity_score)
  );


-- 2. VISUALIZATION 1: "THE ORBIT CANNIBALIZATION TRIANGLE" (Click Results -> 'Graph')
GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.customer_orbit_graph`
MATCH
  p_organic = (t:Traveller {orbit_status: 'IN_CUSTOMER_ORBIT'})-[sl:SHORTLISTED_PRE_CLICK]->(d:Destination),
  p_paid    = (t)-[bk:BOOKED_VIA_CAMPAIGN]->(c:Campaign {channel: 'Affiliate_Partner'})-[td:TARGETS_DESTINATION]->(d),
  p_pool    = (c)-[pl:POOLED_INTO_CLUSTER]->(cl:ExperimentCluster)
RETURN
  TO_JSON(p_organic) AS organic_app_shortlist_path,
  TO_JSON(p_paid)    AS affiliate_captured_booking_path,
  TO_JSON(p_pool)    AS experiment_pooling_path
LIMIT 45;


-- 3. VISUALIZATION 2: YAHOO-BLUEPRINT FULL PLANNING GRAPH TOPOLOGY
GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.planning_graph`
MATCH
  p_seg = (c:Campaign)-[:ATTRACTS_SEGMENT]->(s:OrbitSegment),
  p_dst = (c)-[:TARGETS_DESTINATION]->(d:Destination),
  p_cls = (c)-[:POOLED_INTO_CLUSTER]->(cl:ExperimentCluster)
RETURN
  TO_JSON(p_seg) AS segment_topology,
  TO_JSON(p_dst) AS destination_topology,
  TO_JSON(p_cls) AS cluster_pooling_topology
LIMIT 100;


-- 4. VISUALIZATION 3: ENTERPRISE ONTOLOGY TAXONOMY & CAMPAIGN BINDINGS
GRAPH `YOUR_PROJECT_ID.marketing_incrementality_hub.enterprise_ontology_graph`
MATCH
  p_tax = (leaf:OntologyClass)-[r_sub:SUBCLASS_OF]->(super:OntologyClass),
  p_inst = (c:Campaign)-[r_inst:INSTANCE_OF_CLASS]->(leaf)
RETURN
  TO_JSON(p_tax) AS taxonomy_hierarchy,
  TO_JSON(p_inst) AS physical_campaign_binding
LIMIT 500;
