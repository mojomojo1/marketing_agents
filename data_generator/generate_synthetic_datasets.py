#!/usr/bin/env python3
"""
Deterministic Synthetic Dataset Generator for the Marketing Incrementality,
Borderless Lakehouse (GA4 + Adobe Sessions + Snowflake CRM), Enterprise Ontology,
Planning Graph, TimesFM 3.0 Weather Covariates, and TabFM Blueprint.

Generates neutral "Aurora Holidays" travel & charter package datasets with zero
proprietary or customer-identifiable data.
"""
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "data" / "generated"
LAKEHOUSE_DIR = BASE_DIR / "data" / "borderless_lakehouse"


def calc_weeks_for_power(
    weekly_users: int,
    p0: float,
    rel_mde: float,
    holdout_frac: float = 0.10,
    cuped_r2: float = 0.0,
) -> float:
    """Two-sample proportion power formula (80% power, alpha=0.05 two-sided)."""
    z_term = (1.96 + 0.84) ** 2  # 7.84
    delta = p0 * rel_mde
    variance = p0 * (1.0 - p0) * (1.0 - cuped_r2)
    split_factor = 1.0 / (holdout_frac * (1.0 - holdout_frac))
    total_n_needed = z_term * variance * split_factor / (delta ** 2)
    return round(total_n_needed / max(weekly_users, 1), 1)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    rng = random.Random(20261125)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Destinations (Node Table for Planning & Ontology Graphs)
    destinations = [
        {"destination_id": "DEST-PMI", "destination_name": "Mallorca", "corridor": "Balearics", "avg_booking_eur": 2890.0, "gross_margin_pct": 0.21, "charter_load_factor": 0.88, "orbit_repeat_rate": 0.62, "weather_rain_elasticity": 1.22},
        {"destination_id": "DEST-HER", "destination_name": "Crete", "corridor": "East_Med_Sun", "avg_booking_eur": 3450.0, "gross_margin_pct": 0.24, "charter_load_factor": 0.79, "orbit_repeat_rate": 0.31, "weather_rain_elasticity": 1.28},
        {"destination_id": "DEST-RHO", "destination_name": "Rhodes", "corridor": "East_Med_Sun", "avg_booking_eur": 3180.0, "gross_margin_pct": 0.23, "charter_load_factor": 0.76, "orbit_repeat_rate": 0.29, "weather_rain_elasticity": 1.25},
        {"destination_id": "DEST-LPA", "destination_name": "Gran Canaria", "corridor": "Canaries_Winter_Sun", "avg_booking_eur": 2980.0, "gross_margin_pct": 0.22, "charter_load_factor": 0.82, "orbit_repeat_rate": 0.44, "weather_rain_elasticity": 1.34},
        {"destination_id": "DEST-AYT", "destination_name": "Antalya", "corridor": "East_Med_Family", "avg_booking_eur": 2650.0, "gross_margin_pct": 0.19, "charter_load_factor": 0.84, "orbit_repeat_rate": 0.36, "weather_rain_elasticity": 1.18},
        {"destination_id": "DEST-RVN", "destination_name": "Lapland", "corridor": "Nordic_Experiential", "avg_booking_eur": 4620.0, "gross_margin_pct": 0.27, "charter_load_factor": 0.93, "orbit_repeat_rate": 0.18, "weather_rain_elasticity": 1.05},
    ]
    write_jsonl(OUT_DIR / "destinations.jsonl", destinations)

    # 2. Orbit Segments (Customer propensity / orbit tiers across GA4 + Adobe + Snowflake CRM)
    orbit_segments = [
        {"segment_id": "SEG-ORBIT-HIGH-APP", "segment_name": "Active MyAurora App & Shortlisters", "orbit_tier": "HIGH_ORBIT", "baseline_booking_prob": 0.068, "organic_self_convert_share": 0.76, "description": "Opened MyAurora app or saved a resort shortlist in Adobe Analytics within 14 days pre-click"},
        {"segment_id": "SEG-ORBIT-HIGH-CRM", "segment_name": "Aurora Loyalty Card & Repeat Family Bookers", "orbit_tier": "HIGH_ORBIT", "baseline_booking_prob": 0.054, "organic_self_convert_share": 0.71, "description": "Snowflake CRM Gold/Repeat tier with >=2 package bookings in past 36 months"},
        {"segment_id": "SEG-ORBIT-MID-CONSIDER", "segment_name": "Seasonal Holiday Comparers", "orbit_tier": "MID_ORBIT", "baseline_booking_prob": 0.014, "organic_self_convert_share": 0.34, "description": "Visited destination hub once >30 days ago; comparing direct package vs OTA competitors"},
        {"segment_id": "SEG-ORBIT-LOW-NETNEW", "segment_name": "Net-New Inspiration & Weather Switchers", "orbit_tier": "LOW_ORBIT_NET_NEW", "baseline_booking_prob": 0.0055, "organic_self_convert_share": 0.08, "description": "Zero prior CRM or mobile app footprint; triggered by upper-funnel inspiration or rain spikes"},
    ]
    write_jsonl(OUT_DIR / "orbit_segments.jsonl", orbit_segments)

    # 3. Experiment Clusters (Planning Graph pooling clusters for low-conversion campaigns)
    experiment_clusters = [
        {"cluster_id": "CLUST-AFF-VOUCHER-DACH", "cluster_name": "DACH Affiliate Voucher & Cashback Pool", "recommended_design": "Pulse_Switchback_40pct_Holdout", "pooled_weekly_users": 410000, "pooled_read_weeks": 3.5, "target_mde_rel": 0.06},
        {"cluster_id": "CLUST-MED-DISCOVERY-SOC", "cluster_name": "East Med Sun Discovery Social & Video Pool", "recommended_design": "Graph_Pooled_30pct_CUPED_Holdout", "pooled_weekly_users": 680000, "pooled_read_weeks": 4.8, "target_mde_rel": 0.06},
        {"cluster_id": "CLUST-DACH-SEARCH-GENERIC", "cluster_name": "DACH Generic Holiday Search Geo-Lift Pool", "recommended_design": "Matched_Regional_Geo_Lift", "pooled_weekly_users": 520000, "pooled_read_weeks": 5.2, "target_mde_rel": 0.05},
        {"cluster_id": "CLUST-CANARIES-DV360-LIFT", "cluster_name": "Northern EU Winter Sun DV360 & YouTube Pool", "recommended_design": "DV360_Conversion_Lift_Composite_Funnel", "pooled_weekly_users": 790000, "pooled_read_weeks": 4.2, "target_mde_rel": 0.06},
    ]
    write_jsonl(OUT_DIR / "experiment_clusters.jsonl", experiment_clusters)

    # 4. Campaigns (12 campaigns contrasting OmniMTA aROAS vs BQML mROAS vs Causal iROAS)
    raw_campaigns = [
        ("CMP-AFF-DE-BALEARICS-01", "DE Affiliate Cashback & Voucher - Mallorca", "DE", "Affiliate_Partner", "DealVoucherDE", "DEST-PMI", "CLUST-AFF-VOUCHER-DACH", "SEG-ORBIT-HIGH-APP", 420000.0, 95000, 0.0135, 4.82, 3.95, 1.34, 0.684, "CALIBRATED_DEEPDIVE"),
        ("CMP-AFF-DE-ANTALYA-02", "DE Affiliate Family Voucher - Antalya", "DE", "Affiliate_Partner", "HolidayCashbackDE", "DEST-AYT", "CLUST-AFF-VOUCHER-DACH", "SEG-ORBIT-HIGH-CRM", 310000.0, 72000, 0.0112, 4.45, 3.60, None, 0.642, "UNCALIBRATED"),
        ("CMP-AFF-UK-SUN-03", "UK Affiliate VoucherCodes - Med Late Deals", "UK", "Affiliate_Partner", "VoucherSavvyUK", "DEST-PMI", "CLUST-AFF-VOUCHER-DACH", "SEG-ORBIT-HIGH-APP", 285000.0, 68000, 0.0118, 4.61, 3.72, None, 0.665, "UNCALIBRATED"),
        ("CMP-SEA-DE-BRAND-04", "DE Paid Search Brand Navigation - AuroraHolidays", "DE", "Paid_Search_Brand", "Google_Ads", "DEST-PMI", "CLUST-DACH-SEARCH-GENERIC", "SEG-ORBIT-HIGH-CRM", 510000.0, 145000, 0.0165, 6.10, 4.50, 1.65, 0.745, "CALIBRATED_GEO"),
        ("CMP-SEA-DE-GEN-CRETE-05", "DE Paid Search Generic - All Inclusive Crete", "DE", "Paid_Search_Generic", "Google_Ads", "DEST-HER", "CLUST-DACH-SEARCH-GENERIC", "SEG-ORBIT-MID-CONSIDER", 265000.0, 48000, 0.0072, 2.85, 2.70, None, 0.245, "UNCALIBRATED"),
        ("CMP-SEA-DE-GEN-RHODES-06", "DE Paid Search Generic - Family Sun Rhodes", "DE", "Paid_Search_Generic", "Google_Ads", "DEST-RHO", "CLUST-DACH-SEARCH-GENERIC", "SEG-ORBIT-MID-CONSIDER", 195000.0, 39000, 0.0068, 2.74, 2.62, None, 0.228, "UNCALIBRATED"),
        ("CMP-SOC-UK-CRETE-07", "UK Meta Reels Early Bird - Beach Resorts Crete", "UK", "Paid_Social_Meta", "Meta_Ads", "DEST-HER", "CLUST-MED-DISCOVERY-SOC", "SEG-ORBIT-LOW-NETNEW", 230000.0, 82000, 0.0048, 2.18, 2.05, None, 0.142, "UNCALIBRATED"),
        ("CMP-SOC-DE-RHODES-08", "DE Meta Carousel - Family Club Rhodes", "DE", "Paid_Social_Meta", "Meta_Ads", "DEST-RHO", "CLUST-MED-DISCOVERY-SOC", "SEG-ORBIT-LOW-NETNEW", 210000.0, 76000, 0.0046, 2.12, 1.98, None, 0.155, "UNCALIBRATED"),
        ("CMP-SOC-NL-ANTALYA-09", "NL Instagram Video - Sun & Resorts Antalya", "NL", "Paid_Social_Meta", "Meta_Ads", "DEST-AYT", "CLUST-MED-DISCOVERY-SOC", "SEG-ORBIT-LOW-NETNEW", 175000.0, 64000, 0.0049, 2.24, 2.11, None, 0.168, "UNCALIBRATED"),
        ("CMP-DV360-DE-CANARIES-10", "DE DV360 Connected TV Rain-Trigger - Gran Canaria", "DE", "DV360_Video", "DV360_YouTube", "DEST-LPA", "CLUST-CANARIES-DV360-LIFT", "SEG-ORBIT-LOW-NETNEW", 340000.0, 130000, 0.0052, 2.32, 2.25, 2.78, 0.118, "CALIBRATED_LIFT"),
        ("CMP-DV360-UK-CANARIES-11", "UK YouTube & DV360 Winter Sun - Gran Canaria", "UK", "DV360_Video", "DV360_YouTube", "DEST-LPA", "CLUST-CANARIES-DV360-LIFT", "SEG-ORBIT-LOW-NETNEW", 290000.0, 115000, 0.0050, 2.26, 2.19, None, 0.124, "UNCALIBRATED"),
        ("CMP-DV360-NORDIC-LAPLAND-12", "NORDICS & UK Experiential Video - Lapland Charters", "NORDICS", "DV360_Video", "DV360_YouTube", "DEST-RVN", "CLUST-CANARIES-DV360-LIFT", "SEG-ORBIT-MID-CONSIDER", 185000.0, 42000, 0.0058, 2.95, 2.88, None, 0.190, "UNCALIBRATED"),
    ]

    dest_lookup = {d["destination_id"]: d for d in destinations}
    clust_lookup = {c["cluster_id"]: c for c in experiment_clusters}

    campaigns, edge_camp_dest, edge_camp_seg, edge_camp_clust, holdout_designs = [], [], [], [], []

    for cid, cname, mkt, chan, partner, did, clid, sid, spend, w_users, p0, aroas, mroas, iroas, orbit_sh, cstatus in raw_campaigns:
        naive_10pct_weeks = calc_weeks_for_power(w_users, p0, rel_mde=0.06, holdout_frac=0.10, cuped_r2=0.0)
        pooled_weeks = clust_lookup[clid]["pooled_read_weeks"]
        est_lambda = round(iroas / aroas, 3) if iroas is not None else round(max(0.24, 1.22 - 1.35 * orbit_sh), 3)
        est_iroas = iroas if iroas is not None else round(aroas * est_lambda, 2)
        mta_rev = round(spend * aroas, 2)
        est_inc_rev = round(spend * est_iroas, 2)
        attributed_gap_eur = round(mta_rev - est_inc_rev, 2)

        campaigns.append({
            "campaign_id": cid,
            "campaign_name": cname,
            "market": mkt,
            "channel": chan,
            "partner_name": partner,
            "destination_id": did,
            "cluster_id": clid,
            "primary_segment_id": sid,
            "seasonal_spend_eur": spend,
            "weekly_eligible_users": w_users,
            "baseline_booking_rate": p0,
            "omnimta_attributed_roas": aroas,
            "bqml_marginal_roas": mroas,
            "proven_incremental_roas": iroas,
            "prior_estimated_iroas": est_iroas,
            "calibration_lambda": est_lambda,
            "in_orbit_converter_share": orbit_sh,
            "omnimta_attributed_revenue_eur": mta_rev,
            "estimated_incremental_revenue_eur": est_inc_rev,
            "non_incremental_orbit_leakage_eur": attributed_gap_eur,
            "naive_10pct_holdout_weeks": naive_10pct_weeks,
            "recommended_cluster_read_weeks": pooled_weeks,
            "calibration_status": cstatus,
        })
        edge_camp_dest.append({"edge_id": f"ECD-{cid}", "campaign_id": cid, "destination_id": did, "spend_share": 1.0})
        edge_camp_seg.append({"edge_id": f"ECS-{cid}", "campaign_id": cid, "segment_id": sid, "converter_overlap_share": orbit_sh})
        edge_camp_clust.append({"edge_id": f"ECC-{cid}", "campaign_id": cid, "cluster_id": clid, "pooling_similarity_score": round(0.86 + rng.uniform(0.01, 0.11), 2)})
        holdout_designs.append({
            "design_id": f"HD-{cid}",
            "campaign_id": cid,
            "cluster_id": clid,
            "baseline_booking_rate": p0,
            "target_relative_lift_mde": 0.06,
            "naive_10pct_user_holdout_weeks": naive_10pct_weeks,
            "naive_reads_in_season": naive_10pct_weeks <= 8.0,
            "recommended_method": clust_lookup[clid]["recommended_design"],
            "recommended_holdout_pct": 0.40 if "Switchback" in clust_lookup[clid]["recommended_design"] else 0.30,
            "uses_cuped_orbit_covariate": True,
            "uses_proxy_deposit_shortlist_window": "DV360" in clust_lookup[clid]["recommended_design"],
            "recommended_read_weeks": pooled_weeks,
            "reads_within_8wk_season": pooled_weeks <= 8.0,
            "foregone_bookings_cost_eur": round((spend / 8.0) * pooled_weeks * 0.12, 2),
        })

    write_jsonl(OUT_DIR / "campaigns.jsonl", campaigns)
    write_jsonl(OUT_DIR / "edge_campaign_destination.jsonl", edge_camp_dest)
    write_jsonl(OUT_DIR / "edge_campaign_segment.jsonl", edge_camp_seg)
    write_jsonl(OUT_DIR / "edge_campaign_cluster.jsonl", edge_camp_clust)
    write_jsonl(OUT_DIR / "holdout_designs.jsonl", holdout_designs)

    # 5. Borderless Lakehouse External Datasets (Snowflake CRM + Adobe Analytics) + GA4 Touchpoints
    crm_profiles, adobe_sessions, ga4_touchpoints, uplift_train, uplift_score = [], [], [], [], []
    markets = ["DE", "UK", "NL", "NORDICS"]

    for i in range(1, 1201):
        cust_id = f"AUR-CUST-{i:05d}"
        mkt = markets[i % len(markets)]
        is_high_orbit = (i % 10) < 4
        prior_bookings = rng.choice([2, 3, 4]) if is_high_orbit else rng.choice([0, 0, 0, 1])
        crm_tier = rng.choice(["SILVER", "GOLD_LOYALTY_CARD"]) if is_high_orbit else rng.choice(["NONE", "NONE", "BRONZE"])
        newsletter_opt_in = is_high_orbit or (rng.random() < 0.22)
        days_since_last_trip = rng.randint(90, 340) if prior_bookings > 0 else 9999

        crm_profiles.append({
            "customer_id": cust_id,
            "source_system": "SNOWFLAKE_CRM_ICEBERG_FEDERATED",
            "home_market": mkt,
            "loyalty_tier": crm_tier,
            "lifetime_package_bookings": prior_bookings,
            "newsletter_active": newsletter_opt_in,
            "days_since_last_booking": days_since_last_trip,
            "family_household_flag": (i % 3 == 0),
        })

        app_opens_14d = rng.randint(3, 11) if is_high_orbit else rng.choice([0, 0, 0, 1])
        shortlist_saves_14d = rng.randint(1, 4) if is_high_orbit else (1 if rng.random() < 0.06 else 0)
        configurator_step_reached = 3 if (is_high_orbit and rng.random() < 0.65) else rng.choice([0, 1, 1, 2])
        voucher_tab_detected = is_high_orbit and (rng.random() < 0.42)

        adobe_sessions.append({
            "customer_id": cust_id,
            "adobe_ecid": f"ECID-{1000000 + i}",
            "source_system": "ADOBE_ANALYTICS_S3_PARQUET_BIGLAKE",
            "mobile_app_opens_pre14d": app_opens_14d,
            "resort_shortlist_saves_pre14d": shortlist_saves_14d,
            "checkout_step_pre_click": configurator_step_reached,
            "coupon_search_exit_intent": voucher_tab_detected,
            "browsed_corridor": rng.choice(["Balearics", "East_Med_Sun", "Canaries_Winter_Sun", "East_Med_Family"]),
        })

        if is_high_orbit:
            chosen_camp = rng.choice(["CMP-AFF-DE-BALEARICS-01", "CMP-AFF-DE-ANTALYA-02", "CMP-AFF-UK-SUN-03", "CMP-SEA-DE-BRAND-04"])
            treated = 1 if rng.random() < 0.75 else 0
            p_book = 0.16 + (0.008 * treated)
        else:
            chosen_camp = rng.choice([
                "CMP-SEA-DE-GEN-CRETE-05", "CMP-SEA-DE-GEN-RHODES-06",
                "CMP-SOC-UK-CRETE-07", "CMP-SOC-DE-RHODES-08",
                "CMP-DV360-DE-CANARIES-10", "CMP-DV360-UK-CANARIES-11",
            ])
            treated = 1 if rng.random() < 0.70 else 0
            p_book = 0.022 + (0.038 * treated)

        booked = rng.random() < p_book
        camp_obj = next(c for c in campaigns if c["campaign_id"] == chosen_camp)
        dest_obj = dest_lookup[camp_obj["destination_id"]]
        booking_val = round(dest_obj["avg_booking_eur"] * rng.uniform(0.85, 1.20), 2) if booked else 0.0

        ga4_touchpoints.append({
            "event_id": f"GA4-EVT-{i:06d}",
            "customer_id": cust_id,
            "campaign_id": chosen_camp,
            "destination_id": camp_obj["destination_id"],
            "session_date": str(date(2026, 10, 1) + timedelta(days=i % 45)),
            "exposed_to_paid_media": treated == 1,
            "omnimta_credit_weight": round(rng.uniform(0.55, 0.95), 2) if treated == 1 else 0.0,
            "booked_within_14d": booked,
            "booking_revenue_eur": booking_val,
        })

        feat_row = {
            "customer_id": cust_id,
            "home_market": mkt,
            "loyalty_tier": crm_tier,
            "lifetime_package_bookings": prior_bookings,
            "mobile_app_opens_pre14d": app_opens_14d,
            "resort_shortlist_saves_pre14d": shortlist_saves_14d,
            "checkout_step_pre_click": configurator_step_reached,
            "rain_anomaly_origin_mm": round(rng.uniform(-4.0, 18.0), 1),
            "exposed_to_discovery_media": 1 if (not is_high_orbit and treated == 1) else 0,
            "exposed_to_affiliate_voucher": 1 if (is_high_orbit and treated == 1) else 0,
            "booked_holiday": booked,
        }
        if i <= 950:
            uplift_train.append(feat_row)
        else:
            uplift_score.append(feat_row)

    write_jsonl(LAKEHOUSE_DIR / "snowflake_crm_profiles" / "profiles.jsonl", crm_profiles)
    write_jsonl(LAKEHOUSE_DIR / "adobe_sessions" / "sessions.jsonl", adobe_sessions)
    write_jsonl(OUT_DIR / "ga4_touchpoints.jsonl", ga4_touchpoints)
    write_jsonl(OUT_DIR / "customer_uplift_train.jsonl", uplift_train)
    write_jsonl(OUT_DIR / "customer_uplift_score.jsonl", uplift_score)

    # 6. TimesFM 3.0 Multivariate Covariate Time Series (200 history + 14 future horizon days)
    start_dt = date(2026, 5, 1)
    ts_rows = []
    for corridor, base_b, rain_mult in [
        ("Balearics", 420.0, 6.2),
        ("Canaries_Winter_Sun", 310.0, 8.5),
        ("East_Med_Sun", 365.0, 7.1),
    ]:
        for d_idx in range(214):
            cur_dt = start_dt + timedelta(days=d_idx)
            is_weekend = 1 if cur_dt.weekday() >= 5 else 0
            is_school_holiday = 1 if (cur_dt.month in (7, 8) or (cur_dt.month == 10 and 15 <= cur_dt.day <= 30) or (cur_dt.month == 12)) else 0
            if d_idx >= 200:
                rain_mm = round(14.5 + 5.0 * math.sin(d_idx), 1) if d_idx in (203, 204, 205, 206, 210, 211) else 2.5
                temp_anom = -3.8 if d_idx in (203, 204, 205, 206) else -0.5
                bookings = None
                organic_app_searches = None
            else:
                rain_mm = round(max(0.0, rng.gauss(4.5, 5.5) + (11.0 if d_idx % 19 in (0, 1, 2) else 0.0)), 1)
                temp_anom = round(rng.gauss(0.0, 2.2) - (0.18 * rain_mm), 1)
                seasonal_wave = 55.0 * math.sin(2.0 * math.pi * d_idx / 90.0)
                bookings = round(
                    base_b + seasonal_wave + (48.0 * is_weekend) + (65.0 * is_school_holiday)
                    + (rain_mult * rain_mm) - (7.5 * temp_anom) + rng.gauss(0.0, 14.0),
                    1,
                )
                organic_app_searches = round(bookings * rng.uniform(18.5, 22.0), 0)

            ts_rows.append({
                "booking_date": str(cur_dt),
                "corridor": corridor,
                "package_bookings": bookings,
                "organic_app_searches": organic_app_searches,
                "northern_eu_rain_mm": rain_mm,
                "origin_temp_anomaly_c": temp_anom,
                "is_weekend_int": is_weekend,
                "is_school_holiday_int": is_school_holiday,
            })

    write_jsonl(OUT_DIR / "daily_bookings_weather_ts.jsonl", ts_rows)

    # 7. Yahoo-Blueprint Immutable Decision Log (2 historical calibrated + 1 pending human approval)
    decisions = [
        {
            "decision_id": "DEC-2026-001",
            "campaign_id": "CMP-AFF-DE-BALEARICS-01",
            "cluster_id": "CLUST-AFF-VOUCHER-DACH",
            "measure_finding": "OmniMTA reports 4.82x aROAS (EUR 2.02M rev), but 68.4% of converters were active in MyAurora App/CRM within 14d pre-click; proven iROAS is 1.34x (lambda=0.278).",
            "context_glossary_terms": "omnimta_attributed_roas, incremental_roas, in_orbit_converter, calibration_lambda",
            "proposed_holdout_design": "Pulse_Switchback_40pct_Holdout (completed 4-week checkout voucher suppression)",
            "proposed_budget_delta_eur": -140000.0,
            "reallocate_to_campaign_id": "CMP-DV360-DE-CANARIES-10",
            "expected_incremental_bookings_gain": 128,
            "approval_status": "EXECUTED_CALIBRATED",
            "approved_by": "hanna.weber@aurora-holidays.example",
            "created_at": "2026-10-18T09:30:00Z",
        },
        {
            "decision_id": "DEC-2026-002",
            "campaign_id": "CMP-DV360-DE-CANARIES-10",
            "cluster_id": "CLUST-CANARIES-DV360-LIFT",
            "measure_finding": "OmniMTA under-credits upper-funnel CTV at 2.32x aROAS, whereas DV360 Conversion Lift proved 2.78x iROAS (lambda=1.198) with 88.2% net-new Low-Orbit households.",
            "context_glossary_terms": "incremental_roas, seasonal_power_window, calibration_lambda",
            "proposed_holdout_design": "DV360_Conversion_Lift_Composite_Funnel (4.2 weeks read time)",
            "proposed_budget_delta_eur": 140000.0,
            "reallocate_to_campaign_id": "CMP-DV360-DE-CANARIES-10",
            "expected_incremental_bookings_gain": 131,
            "approval_status": "EXECUTED_CALIBRATED",
            "approved_by": "hanna.weber@aurora-holidays.example",
            "created_at": "2026-10-19T14:15:00Z",
        },
        {
            "decision_id": "DEC-2026-003",
            "campaign_id": "CMP-AFF-DE-ANTALYA-02",
            "cluster_id": "CLUST-AFF-VOUCHER-DACH",
            "measure_finding": "Uncalibrated campaign showing 4.45x OmniMTA aROAS, while Planning Graph reveals 64.2% High-Orbit CRM overlap; naive 10% holdout would take 36.6 weeks (misses season).",
            "context_glossary_terms": "in_orbit_converter, seasonal_power_window, omnimta_attributed_roas",
            "proposed_holdout_design": "Pool into CLUST-AFF-VOUCHER-DACH with 40% Pulse Switchback Holdout (reads in 3.5 weeks) and shift EUR 85,000 provisional budget to Crete/Rhodes Discovery Pool.",
            "proposed_budget_delta_eur": -85000.0,
            "reallocate_to_campaign_id": "CMP-SOC-UK-CRETE-07",
            "expected_incremental_bookings_gain": 74,
            "approval_status": "PENDING_HUMAN_APPROVAL",
            "approved_by": None,
            "created_at": "2026-11-25T08:00:00Z",
        },
    ]
    write_jsonl(OUT_DIR / "decision_log.jsonl", decisions)
    write_jsonl(
        OUT_DIR / "edge_campaign_decision.jsonl",
        [{"decision_id": d["decision_id"], "campaign_id": d["campaign_id"], "approval_status": d["approval_status"]} for d in decisions],
    )
    print(f"Generated synthetic Aurora Holidays datasets in {OUT_DIR} and {LAKEHOUSE_DIR}")


if __name__ == "__main__":
    main()
