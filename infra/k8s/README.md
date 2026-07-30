# Manifiestos de Kubernetes (ilustrativos)

**No se aplicaron contra un cluster real** — igual que el resto de `infra/`,
son el equivalente en K8s de lo que ya corre de verdad en
`docker-compose.yml`, pensados para mostrar el patrón de despliegue
completo (Deployments, Services, HPA, NetworkPolicy, PVC, Ingress) con las
mismas reglas de acceso a datos que tiene el resto del repo — no para
copiar y pegar en producción sin revisar los placeholders.

## Qué modela cada archivo

| Archivo | Contenido |
|---|---|
| `00-namespace.yaml` | Namespace `rag-agentico` |
| `01-configmap.yaml` | Config no sensible (mismas variables que `.env.example`) |
| `02-secret.yaml.example` | Plantilla de secrets — copiar a `02-secret.yaml` (gitignoreado) o generar con `kubectl create secret` |
| `03-pvc.yaml` | Un PVC compartido (`rag-data`, RWX) montado con distinto `subPath` por servicio — el equivalente K8s de `./data` en docker-compose — más un PVC aparte (RWO) para el cache del modelo de `embedding-service` |
| `10-auth-service.yaml` … `16-ui-service.yaml` | Deployment + Service (+ HPA / NetworkPolicy / Ingress según el caso) por microservicio |

## Antes de aplicar esto en un cluster real

1. **Construir y publicar las 7 imágenes** en un registro accesible por el
   cluster (`infra/docker/*.Dockerfile`), y reemplazar `image:
   rag-agentico/<servicio>:latest` en cada manifiesto por la referencia real
   (`ghcr.io/tu-org/rag-agentico-auth-service:sha-...`, etc.).
2. **Storage class RWX**: el PVC `rag-data` necesita `ReadWriteMany`
   (varios pods de distintos servicios montan subcarpetas del mismo volumen
   a la vez) — EFS en EKS, Filestore en GKE, Azure Files en AKS. Si el
   cluster no tiene una StorageClass RWX por defecto, hay que crearla y
   referenciarla en `03-pvc.yaml` (`storageClassName`).
3. **Secrets reales**: completar `02-secret.yaml` (o generarlo directo con
   `kubectl create secret generic rag-secrets --from-literal=...`, ver el
   comentario en el `.example`). Para producción, preferir un secret manager
   externo (Sealed Secrets / External Secrets Operator) en vez del Secret
   nativo de K8s, que solo ofusca en base64.
4. **NetworkPolicy necesita un CNI que la soporte** (Calico, Cilium, etc.) —
   con el CNI por defecto de algunos clusters administrados (ej. GKE sin
   Dataplane V2) la `NetworkPolicy` de `13-confidential-mcp-server.yaml` se
   aplica pero no se hace cumplir. Verificar antes de asumir que ese
   aislamiento de red está activo.
5. **Ingress**: `16-ui-service.yaml` asume un `ingress-nginx` instalado y un
   dominio real (`rag-agentico.example.com` es un placeholder) con su
   certificado TLS — ajustar `ingressClassName`, `host` y `secretName` al
   controller/dominio que se use.

## Decisiones de escalado (por qué no todo tiene `replicas: 2+` / HPA)

- `auth-service`, `monitoring-service`, `ingestion-service`: **`replicas: 1`,
  sin HPA a propósito**. Los tres escriben a un archivo SQLite propio, que no
  soporta bien múltiples escritores concurrentes sobre un filesystem de red.
  Escalarlos de verdad requiere migrar esas bases a Postgres (o similar)
  primero — no es solo subir el número de réplicas.
- `confidential-mcp-server`, `agent-orchestrator-service`, `embedding-service`,
  `ui-service`: estos sí escalan horizontalmente sin problema (son
  stateless o de solo lectura sobre Chroma) — tienen HPA basado en CPU.
- `ui-service` tiene `sessionAffinity: ClientIP` porque Streamlit guarda la
  sesión (login, historial de chat) en memoria del proceso — sin afinidad,
  un usuario podría caer en otro pod y "perder" la sesión a mitad de una
  conversación. Es una mitigación parcial (un restart del pod igual pierde
  el estado), no una solución completa de alta disponibilidad.

## Aplicar (una vez resueltos los puntos de arriba)

```bash
cp infra/k8s/02-secret.yaml.example infra/k8s/02-secret.yaml
# completar infra/k8s/02-secret.yaml con valores reales

kubectl apply -k infra/k8s/
kubectl -n rag-agentico get pods -w
```
