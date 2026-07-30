# IaC ilustrativo (Google Cloud Run)

**Este Terraform no se aplicó ni se validó contra una cuenta de nube real.**
Es un ejemplo concreto de cómo llevar los 7 microservicios de
`docker-compose.yml` a un runtime de contenedores serverless, pensado para
mostrar el patrón — no para `terraform apply` directo. Antes de usarlo en
serio: revisar cuotas, costos, y las notas de seguridad de cada recurso.

## Qué modela

- Un `google_cloud_run_v2_service` por microservicio (via `for_each` sobre
  `local.services`, para no repetir 7 bloques casi idénticos).
- `ui_service` es el único con `ingress = INGRESS_TRAFFIC_ALL` y
  `allUsers` como invoker — es la única cara pública del sistema.
- El resto queda con `INGRESS_TRAFFIC_INTERNAL_ONLY` + IAM restringido a una
  service account compartida (`rag-internal-caller`): así se refleja en
  infra la misma regla que ya aplica en `docker-compose.yml` (nadie externo
  puede pegarle directo a `auth_service`, `agent_orchestrator_service`, etc.).
- Persistencia de Chroma via buckets de GCS montados como volumen en Cloud
  Run v2 (soportado nativamente) — resuelve el problema de que Cloud Run es
  efímero, aunque con más latencia de I/O que un disco local. El bucket
  confidencial solo debería estar habilitado, en un despliegue real, para las
  service accounts de `confidential_ingestion_service` y
  `confidential_mcp_server` (acá se simplificó reusando la SA compartida —
  ver el comentario en `main.tf`).

## Cómo adaptar a otro proveedor

El principal desafío al portar esto es la persistencia de ChromaDB (los
microservicios de cómputo en sí son contenedores estándar, portables tal
cual):

- **AWS**: no hay equivalente directo a montar un bucket S3 como filesystem
  en App Runner. Opciones: (a) Fargate + un volumen EFS montado (deja de ser
  "serverless puro" pero sigue siendo contenedores sin gestionar servidores),
  o (b) migrar de ChromaDB self-hosted a un vector store gestionado
  (pgvector en RDS/Aurora Serverless, OpenSearch Serverless, Pinecone) y
  correr todo en App Runner o Lambda + API Gateway.
- **Azure**: Container Apps soporta montar Azure Files como volumen
  persistente de forma nativa — el equivalente más directo a este ejemplo.
- En cualquier proveedor: reemplazar las URLs internas (`*_SERVICE_URL` del
  `.env`) por las URLs/DNS que asigne cada plataforma, y la autenticación
  service-to-service por el mecanismo IAM nativo (Cloud Run IAM invoker,
  AWS IAM + SigV4, o Azure AD/Managed Identity).

## Variables requeridas

```bash
export TF_VAR_project_id="mi-proyecto-gcp"
export TF_VAR_jwt_secret="..."
export TF_VAR_google_api_key="..."
```
