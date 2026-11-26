#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
[[ -f "${BASE_DIR}/.env" ]] && set -a && source "${BASE_DIR}/.env" && set +a

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env}"
REGION="${REGION:-us-central1}"
BQ_LOCATION="${BQ_LOCATION:-US}"
BQ_DATASET="${BQ_DATASET:-marketing_incrementality_hub}"
GLOSSARY_ID="${GLOSSARY_ID:-marketing-incrementality-glossary}"
DATAPLEX_LOCATION="${DATAPLEX_LOCATION:-us}"
AGENT_SERVICE_NAME="${AGENT_SERVICE_NAME:-marketing-decisioning-agent}"
AGENT_MODEL="${AGENT_MODEL:-gemini-2.5-flash}"
SA_NAME="marketing-decisioning-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "=== 1. Ensuring Least-Privilege Agent Service Account (${SA_EMAIL}) ==="
gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "${SA_NAME}" --display-name="Marketing Decisioning ADK Agent SA" --project="${PROJECT_ID}"

for role in roles/aiplatform.user roles/mcp.toolUser roles/bigquery.jobUser roles/bigquery.dataEditor roles/dataplex.viewer roles/datalineage.viewer roles/storage.objectViewer; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" --member="serviceAccount:${SA_EMAIL}" --role="${role}" --quiet >/dev/null || true
done

echo "=== 2. Deploying ADK + Managed BigQuery MCP Agent to Cloud Run ==="
gcloud run deploy "${AGENT_SERVICE_NAME}" \
  --source="${BASE_DIR}/agents/marketing_decisioning_agent" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --no-allow-unauthenticated \
  --set-env-vars="GOOGLE_CLOUD_PROJECT=${PROJECT_ID},BQ_DATASET=${BQ_DATASET},BQ_LOCATION=${BQ_LOCATION},DATAPLEX_LOCATION=${DATAPLEX_LOCATION},GLOSSARY_ID=${GLOSSARY_ID},AGENT_MODEL=${AGENT_MODEL}"

echo "=== Cloud Run ADK Decisioning Agent Deployed Successfully! ==="
