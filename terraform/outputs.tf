output "lakehouse_bucket" {
  value = google_storage_bucket.lakehouse.name
}

output "bigquery_dataset" {
  value = google_bigquery_dataset.marketing_hub.dataset_id
}

output "biglake_connection_service_account" {
  value = google_bigquery_connection.vertex_biglake.cloud_resource[0].service_account_id
}

output "agent_service_account_email" {
  value = google_service_account.decisioning_agent_sa.email
}
