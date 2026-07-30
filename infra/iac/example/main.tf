# Terraform ILUSTRATIVO (no se aplicó ni se validó contra una cuenta real) —
# ver infra/iac/example/README.md. Ejemplifica cómo desplegar los 7
# microservicios como contenedores serverless en Google Cloud Run,
# asumiendo que las imágenes ya se publicaron en Artifact Registry con el
# mismo nombre que cada servicio (guiones en vez de guiones bajos).

terraform {
  required_version = ">= 1.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  repo = "${var.region}-docker.pkg.dev/${var.project_id}/rag-agentico"

  # Env vars comunes a todos los servicios. Cada servicio puede necesitar
  # además las suyas (URLs internas, etc.) — omitidas acá por brevedad, ver
  # .env.example para la lista completa.
  common_env = {
    JWT_SECRET          = var.jwt_secret
    JWT_ALGORITHM       = "HS256"
    GOOGLE_API_KEY      = var.google_api_key
    EMBEDDINGS_PROVIDER = "google"
    EMBEDDINGS_MODEL    = "models/text-embedding-004"
    LANGCHAIN_TRACING_V2 = "true"
  }

  # allow_unauthenticated=true SOLO para ui_service: es el único servicio de
  # cara pública. Todos los demás quedan con ingress interno + IAM.
  services = {
    auth_service = {
      port                  = 8001
      allow_unauthenticated = false
      volume_mount          = null
    }
    ingestion_service = {
      port                  = 8002
      allow_unauthenticated = false
      volume_mount          = "public"
    }
    confidential_ingestion_service = {
      port                  = 8003
      allow_unauthenticated = false
      volume_mount          = "confidential"
    }
    confidential_mcp_server = {
      port                  = 8004
      allow_unauthenticated = false
      volume_mount          = "confidential"
    }
    agent_orchestrator_service = {
      port                  = 8005
      allow_unauthenticated = false
      volume_mount          = "public"
    }
    monitoring_service = {
      port                  = 8006
      allow_unauthenticated = false
      volume_mount          = null
    }
    ui_service = {
      port                  = 8501
      allow_unauthenticated = true
      volume_mount          = null
    }
  }
}

resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "rag-agentico"
  format        = "DOCKER"
}

# Cloud Run es stateless/efímero por diseño; ChromaDB necesita disco
# persistente. Acá se resuelve montando cada colección como un volumen GCS
# (soportado nativamente por Cloud Run v2) — funcional pero con latencia de
# I/O más alta que un disco local. Para un volumen de datos más grande, migrar
# a un vector store gestionado (ver README de esta carpeta) suele ser mejor.
resource "google_storage_bucket" "chroma_public" {
  name                        = "${var.project_id}-rag-chroma-public"
  location                    = var.region
  uniform_bucket_level_access = true
}

resource "google_storage_bucket" "chroma_confidential" {
  name                        = "${var.project_id}-rag-chroma-confidential"
  location                    = var.region
  uniform_bucket_level_access = true
  # En un despliegue real: IAM restringido solo a las service accounts de
  # confidential_ingestion_service y confidential_mcp_server (no a
  # `internal_caller`, que es la identidad que usan el resto de los servicios).
}

resource "google_service_account" "internal_caller" {
  account_id   = "rag-internal-caller"
  display_name = "Identidad usada por los microservicios para llamarse entre sí"
}

resource "google_cloud_run_v2_service" "service" {
  for_each = local.services

  name     = replace(each.key, "_", "-")
  location = var.region
  ingress  = each.value.allow_unauthenticated ? "INGRESS_TRAFFIC_ALL" : "INGRESS_TRAFFIC_INTERNAL_ONLY"

  template {
    service_account = google_service_account.internal_caller.email

    containers {
      image = "${local.repo}/${replace(each.key, "_", "-")}:${var.image_tag}"

      ports {
        container_port = each.value.port
      }

      dynamic "env" {
        for_each = local.common_env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "volume_mounts" {
        for_each = each.value.volume_mount == "public" ? [1] : []
        content {
          name       = "chroma-public"
          mount_path = "/data/chroma_public"
        }
      }

      dynamic "volume_mounts" {
        for_each = each.value.volume_mount == "confidential" ? [1] : []
        content {
          name       = "chroma-confidential"
          mount_path = "/data/chroma_confidential"
        }
      }
    }

    dynamic "volumes" {
      for_each = each.value.volume_mount == "public" ? [1] : []
      content {
        name = "chroma-public"
        gcs {
          bucket    = google_storage_bucket.chroma_public.name
          read_only = false
        }
      }
    }

    dynamic "volumes" {
      for_each = each.value.volume_mount == "confidential" ? [1] : []
      content {
        name = "chroma-confidential"
        gcs {
          bucket    = google_storage_bucket.chroma_confidential.name
          read_only = false
        }
      }
    }
  }
}

# ui_service es el único de cara pública.
resource "google_cloud_run_v2_service_iam_member" "public_ui" {
  name     = google_cloud_run_v2_service.service["ui_service"].name
  location = var.region
  role     = "roles/run.invoker"
  project  = var.project_id
  member   = "allUsers"
}

# El resto solo puede ser invocado por la identidad interna compartida.
resource "google_cloud_run_v2_service_iam_member" "internal_invoker" {
  for_each = { for k, v in local.services : k => v if !v.allow_unauthenticated }

  name     = google_cloud_run_v2_service.service[each.key].name
  location = var.region
  role     = "roles/run.invoker"
  project  = var.project_id
  member   = "serviceAccount:${google_service_account.internal_caller.email}"
}
