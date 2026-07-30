variable "project_id" {
  description = "ID del proyecto de GCP"
  type        = string
}

variable "region" {
  description = "Región donde se despliegan los servicios de Cloud Run"
  type        = string
  default     = "us-central1"
}

variable "image_tag" {
  description = "Tag de las imágenes ya publicadas en Artifact Registry (ej. el SHA del commit)"
  type        = string
  default     = "latest"
}

variable "jwt_secret" {
  description = "Secreto para firmar/verificar JWT — pasar vía TF_VAR_jwt_secret, nunca hardcodeado"
  type        = string
  sensitive   = true
}

variable "google_api_key" {
  description = "API key de Google AI (Gemini) — pasar vía TF_VAR_google_api_key"
  type        = string
  sensitive   = true
}
