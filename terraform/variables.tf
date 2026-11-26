variable "project_id" {
  description = "Target Google Cloud Project ID"
  type        = string
}

variable "region" {
  description = "Primary GCP compute & Cloud Run region (e.g. us-central1 or europe-west3)"
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery & GCS Lakehouse location (US or EU)"
  type        = string
  default     = "US"
}

variable "bq_dataset_id" {
  description = "BigQuery Dataset ID for the Marketing Incrementality & Planning Graph Hub"
  type        = string
  default     = "marketing_incrementality_hub"
}

variable "biglake_connection_id" {
  description = "BigQuery Cloud Resource Connection ID for BigLake & Vertex AI functions"
  type        = string
  default     = "vertexai_connection"
}
