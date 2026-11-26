locals {
  bucket_name = "${var.project_id}-marketing-lakehouse"
  required_apis = [
    "bigquery.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "biglake.googleapis.com",
    "storage.googleapis.com",
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "aiplatform.googleapis.com",
    "geminidataanalytics.googleapis.com",
    "discoveryengine.googleapis.com",
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com",
  ]
}

resource "google_project_service" "enabled_apis" {
  for_each           = toset(local.required_apis)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_storage_bucket" "lakehouse" {
  name                        = local.bucket_name
  location                    = var.bq_location
  uniform_bucket_level_access = true
  force_destroy               = true
  depends_on                  = [google_project_service.enabled_apis]
}

resource "google_bigquery_dataset" "marketing_hub" {
  dataset_id  = var.bq_dataset_id
  location    = var.bq_location
  description = "Marketing Incrementality, Borderless Lakehouse, Ontology & Planning Graph Hub"
  depends_on  = [google_project_service.enabled_apis]
}

resource "google_bigquery_connection" "vertex_biglake" {
  connection_id = var.biglake_connection_id
  location      = lower(var.bq_location)
  friendly_name = "BigLake & Vertex AI Multimodal Connection"
  cloud_resource {}
  depends_on = [google_project_service.enabled_apis]
}

resource "google_project_iam_member" "connection_storage_viewer" {
  project = var.project_id
  role    = "roles/storage.objectViewer"
  member  = "serviceAccount:${google_bigquery_connection.vertex_biglake.cloud_resource[0].service_account_id}"
}

resource "google_project_iam_member" "connection_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_bigquery_connection.vertex_biglake.cloud_resource[0].service_account_id}"
}

# Least-Privilege Service Account for the ADK + Managed BigQuery MCP Decisioning Agent
resource "google_service_account" "decisioning_agent_sa" {
  account_id   = "marketing-decisioning-sa"
  display_name = "Marketing Decisioning & Incrementality ADK Agent SA"
  depends_on   = [google_project_service.enabled_apis]
}

resource "google_project_iam_member" "agent_sa_roles" {
  for_each = toset([
    "roles/aiplatform.user",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataEditor",
    "roles/dataplex.viewer",
    "roles/datalineage.viewer",
    "roles/storage.objectViewer",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.decisioning_agent_sa.email}"
}
