output "ui_service_url" {
  description = "URL pública de la UI Streamlit (única cara expuesta a internet)"
  value       = google_cloud_run_v2_service.service["ui_service"].uri
}
