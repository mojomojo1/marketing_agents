#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
[[ -f "${BASE_DIR}/.env" ]] && set -a && source "${BASE_DIR}/.env" && set +a

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env}"
PROJECT_NUMBER="${PROJECT_NUMBER:-$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')}"
BQ_DATASET="${BQ_DATASET:-marketing_incrementality_hub}"
DATAPLEX_LOCATION="${DATAPLEX_LOCATION:-us}"
GLOSSARY_ID="${GLOSSARY_ID:-marketing-incrementality-glossary}"
REGION="${REGION:-us-central1}"

echo "1. Verifying BigQuery Hub + Planning Graph (ISO GQL)..."
bq query --project_id="${PROJECT_ID}" --use_legacy_sql=false \
  "GRAPH \`${PROJECT_ID}.${BQ_DATASET}.planning_graph\` MATCH (c:Campaign)-[:POOLED_INTO_CLUSTER]->(cl:ExperimentCluster) RETURN COUNT(c) AS campaigns_in_graph, COUNT(DISTINCT cl.cluster_id) AS clusters"

echo "2. Resetting DEC-2026-003 to PENDING_HUMAN_APPROVAL..."
bq query --project_id="${PROJECT_ID}" --use_legacy_sql=false \
  "UPDATE \`${PROJECT_ID}.${BQ_DATASET}.decision_log\` SET approval_status = 'PENDING_HUMAN_APPROVAL', approved_by = NULL WHERE decision_id = 'DEC-2026-003'"

echo "3. Checking Knowledge Catalog Glossary, Enrichment Scans & Change Requests..."
TOKEN="$(gcloud auth print-access-token)"
curl -s -H "Authorization: Bearer ${TOKEN}" -H "X-Goog-User-Project: ${PROJECT_ID}" \
  "https://dataplex.googleapis.com/v1/projects/${PROJECT_ID}/locations/global/glossaries/${GLOSSARY_ID}/terms" | grep -E '"displayName"' || true
gcloud dataplex datascans list --location="${REGION}" --project="${PROJECT_ID}" --format="table(name.basename(),type,state)"
curl -s -H "Authorization: Bearer ${TOKEN}" -H "X-Goog-User-Project: ${PROJECT_ID}" \
  "https://dataplex.googleapis.com/v1/projects/${PROJECT_ID}/locations/${DATAPLEX_LOCATION}/changeRequests" | grep -E '"name"|"state"' | head -n 6 || true

echo "4. Checking Live Google Cloud Data Lineage (:searchLinks on decision_log)..."
curl -s -X POST -H "Authorization: Bearer ${TOKEN}" -H "X-Goog-User-Project: ${PROJECT_ID}" -H "Content-Type: application/json" \
  "https://datalineage.googleapis.com/v1/projects/${PROJECT_NUMBER}/locations/${DATAPLEX_LOCATION}:searchLinks" \
  -d "{\"target\":{\"fullyQualifiedName\":\"bigquery:${PROJECT_ID}.${BQ_DATASET}.decision_log\"}}" | grep -E '"fullyQualifiedName"' | head -n 6 || true

echo "All Marketing Incrementality Blueprint components verified!"
