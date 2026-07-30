# RAG Agéntico Empresarial

Sistema de RAG agéntico para una empresa: responde consultas y ejecuta
acciones sobre documentación técnica/comercial de productos, respeta
permisos por perfil de usuario (`admin` / `crew` / `public`), separa
estrictamente la información confidencial detrás de un servidor MCP
dedicado, y se auto-monitorea para detectar alucinaciones y desvíos.

Arquitectura de microservicios, pensada para correr como contenedores
serverless (Cloud Run / App Runner / Container Apps) en producción. **Este
repo no se desplegó a la nube**, pero el sistema soporta oficialmente **dos
formas de correrlo en local**, documentadas y verificadas ambas — ver
[Modos de ejecución](#modos-de-ejecución):

- **Contenerizado** (`docker-compose`): cada uno de los 7 microservicios en
  su propio contenedor, igual a como se desplegaría en producción.
- **Nativo** (`run_local.sh`): los mismos 7 servicios como procesos Python
  directos en la máquina, sin Docker — más liviano para iterar.

Ambos modos leen/escriben la misma carpeta `data/`, así que se puede
alternar entre uno y otro sin perder usuarios, documentos indexados ni
historial de monitoreo. Para el camino a producción real hay además un
ejemplo de IaC ilustrativo (ver [`infra/iac/example`](infra/iac/example/README.md)).

## Arquitectura

```
                    ┌───────────────┐
   navegador ──────▶│   ui_service   │  (Streamlit, único de cara pública)
                    └───┬───────┬───┘
                        │       │
                 login  │       │ chat
                        ▼       ▼
              ┌──────────┐   ┌────────────────────────┐   ┌────────────────────┐
              │  auth    │   │ agent_orchestrator      │──▶│ monitoring_service  │
              │  service │   │ service (LangGraph)      │   │ (runs, flags, uso   │
              └────┬─────┘   │  router → hybrid_retrieve│   │  por agente)        │
                   │         │  → confidential_retrieve │   └────────────────────┘
              users.db       │  → rerank → generate      │
                             │  → groundedness → respond │
                             └───┬──────────────────┬────┘
                                 │                   │
                     Chroma público          MCP (Streamable HTTP,
                   (BM25 + vectorial,         JWT verificado acá)
                    filtrado por rol)                │
                                 ▲          ┌─────────▼──────────────┐
                                 │          │ confidential_mcp_server │
                       ┌─────────┴────────┐ └─────────┬──────────────┘
                       │ ingestion_service │           │
                       │ (público +        │  Chroma confidencial
                       │  confidencial)    │
                       └─────────┬─────────┘
                                 │ HTTP (embed_documents / embed_query)
                                 ▼
                       ┌───────────────────┐
                       │ embedding_service  │  (único proceso que carga
                       │ (local, sin cuota) │   el modelo de embeddings)
                       └───────────────────┘
```

`agent_orchestrator_service` y `ui_service` **nunca** montan el volumen de
Chroma confidencial ni la carpeta de documentos confidenciales — verificable
directamente en `docker-compose.yml`. La única forma de **leer** esos datos
es a través de `confidential_mcp_server`, que además re-verifica el JWT del
usuario de forma independiente (no confía en el rol que le pase el
orquestador). `ingestion_service` sí toca ambos (público y confidencial),
pero solo como etapa de *carga* batch disparada por un admin — nunca sirve
datos a un usuario final.

El modelo de embeddings **y** el cross-encoder de rerank viven en un único
lugar (`embedding_service`): ingesta, retrieval del orquestador, rerank y
búsqueda del MCP confidencial le piden todo por HTTP en vez de cargar los
modelos cada uno — así `sentence-transformers`/`torch` (la dependencia
pesada) está instalada en una sola imagen del sistema en vez de duplicarse,
y además garantiza que indexar y buscar siempre usan el mismo modelo de
embeddings (mezclar dos rompería la búsqueda semántica).

## Roles y permisos

| Rol      | Cómo se obtiene                          | Puede ver                                                   | Acciones extra en la UI                  |
|----------|-------------------------------------------|---------------------------------------------------------------|-------------------------------------------|
| `public` | Sin login                                  | Docs con `visibility: public`                                  | —                                          |
| `crew`   | Usuario creado por un admin                | + Docs con `visibility: internal` + confidenciales `min_role: crew` | —                                          |
| `admin`  | Usuario creado por un admin (o el de arranque) | Todo                                                          | Alta de usuarios, dashboard de monitoreo   |

## Estructura del repo

```
libs/       # librerías compartidas entre microservicios (no se despliegan solas)
  common/            # settings, logging, JWT, schemas Pydantic compartidos
  ingestion_core/    # loaders PDF/Word/Excel, chunking, manifest, Chroma
  retrieval_core/    # búsqueda híbrida (BM25+vectorial), filtro por rol, rerank
  agents_core/       # wrapper multi-proveedor con fallback (hasta 3 agentes)
  embeddings_client/ # cliente HTTP hacia embedding_service
  mcp_client/        # cliente MCP usado por el orquestador

services/   # microservicios desplegables de forma independiente
  auth_service/                # login, alta de usuarios, JWT
  embedding_service/           # único proceso que carga el modelo de embeddings
  ingestion_service/           # ingesta incremental — docs públicos y confidenciales
  confidential_mcp_server/     # única puerta de LECTURA a lo confidencial
  agent_orchestrator_service/  # el grafo LangGraph + /chat
  monitoring_service/          # log de corridas, flags, uso por agente
  ui_service/                  # Streamlit (chat, admin usuarios, monitoreo)

data/       # documentos de origen + bases vectoriales (no versionado)
infra/      # Dockerfiles por servicio + IaC ilustrativo (Terraform/Cloud Run + K8s)
tests/      # pytest
```

## Modos de ejecución

Preparación común a los dos modos:

1. `cp .env.example .env` y completar al menos `GOOGLE_API_KEY`,
   `JWT_SECRET` y `BOOTSTRAP_ADMIN_PASSWORD`. Opcional: `LANGCHAIN_API_KEY`
   para ver las trazas en LangSmith.
2. Colocar documentos de prueba:
   - `data/docs/public/` → visibles para cualquiera.
   - `data/docs/internal/` → visibles solo para `crew`/`admin`.
   - `data/confidential_docs/crew/` y `data/confidential_docs/admin/` →
     solo accesibles vía el MCP confidencial, con el `min_role` correspondiente.

A partir de acá, elegir uno de los dos modos (no correr los dos a la vez:
compiten por los mismos puertos, 8001-8007 y 8501).

### Contenerizado (Docker)

Cada servicio aislado en su propio contenedor — el modo que más se parece a
un despliegue real. Necesita Docker (o Colima en Mac, ver más abajo) y algo
más de disco: `agent_orchestrator_service` + `embedding_service` rondan
varios GB entre las dos por las dependencias de ML.

```bash
docker-compose up --build
```

`docker-compose down` para bajar todo; `-v` además si se quieren borrar los
volúmenes (usuarios, tickets, historial de monitoreo — los documentos e
índices en `data/` NO se tocan, están montados desde el host).

> **Mac sin Docker Desktop**: instalar la combinación `colima` + `docker`
> (CLI) + `docker-compose`, que da un daemon Docker real sin la app gráfica:
> ```bash
> brew install docker docker-compose colima
> colima start --cpu 4 --memory 6 --disk 40
> ```
> `colima start` hay que correrlo una vez por sesión/reinicio de la Mac (el
> daemon no sobrevive un reboot). Si el build de Docker falla con errores de
> I/O raros, probablemente el disco de la VM de Colima se quedó sin espacio
> en el host — `colima delete` y volver a `colima start` lo soluciona (no
> toca nada del proyecto, solo el caché de imágenes).

### Nativo (sin Docker)

Los mismos 7 servicios como procesos Python directos en la máquina. Más
liviano y más rápido para iterar; a cambio, pierde el aislamiento de
filesystem entre servicios que dan los contenedores (ver
[Arquitectura](#arquitectura) — la separación de datos confidenciales pasa
a ser solo lógica, no forzada por volúmenes).

Instalar las dependencias de los 7 servicios en el entorno de Python que se
vaya a usar (uno solo alcanza, no hace falta un venv por servicio):

```bash
pip install -r requirements-dev.txt \
  -r services/auth_service/requirements.txt \
  -r services/embedding_service/requirements.txt \
  -r services/ingestion_service/requirements.txt \
  -r services/confidential_mcp_server/requirements.txt \
  -r services/agent_orchestrator_service/requirements.txt \
  -r services/monitoring_service/requirements.txt \
  -r services/ui_service/requirements.txt
```

Levantar y bajar todo:

```bash
./run_local.sh   # arranca los 7 en el orden correcto, esperando healthchecks
./stop_local.sh  # los baja a todos
```

`run_local.sh` toma las keys/secrets del `.env` real pero pisa las URLs
internas y las rutas de datos para que todo corra contra `localhost` y
`./data/` (en vez de los nombres de host y rutas absolutas que usa
`docker-compose`). Logs de cada servicio en `.run/*.log`.

### Después de levantar, con cualquiera de los dos modos

Abrir `http://localhost:8501`. Loguearse con `BOOTSTRAP_ADMIN_USER` /
`BOOTSTRAP_ADMIN_PASSWORD` del `.env` para dar de alta al resto de los
usuarios desde "Gestión de usuarios".

La primera vez que arranca `ingestion_service` procesa tanto lo público como
lo confidencial y crea las bases vectoriales (si no existen). En arranques
siguientes, solo procesa los archivos nuevos o modificados (se trackea por
hash en un manifest SQLite) — y admite reindexar bajo demanda (admin-only):
`POST /reindex/public` y `POST /reindex/confidential`. Desde la UI, el panel
de admin tiene botones para ambos.

## Módulo de agentes (fallback multi-proveedor)

Configurado en [`libs/agents_core/agents_config.yaml`](libs/agents_core/agents_config.yaml):
hasta 3 agentes con prioridad; hoy solo Google/Gemini está `enabled: true`
(es el único con API key real). Para sumar OpenAI o Anthropic alcanza con
cargar la key en `.env` y poner `enabled: true` — no hace falta tocar
código. Cuando un agente devuelve un error de cuota/rate-limit, el sistema
pasa automáticamente al siguiente en orden de prioridad
([`libs/agents_core/fallback.py`](libs/agents_core/fallback.py)).

## Embeddings (servicio centralizado)

`embedding_service` es el único proceso que carga el modelo de embeddings;
el resto de los servicios (`ingestion_service`, `agent_orchestrator_service`,
`confidential_mcp_server`) le piden los vectores por HTTP via
[`libs/embeddings_client`](libs/embeddings_client/client.py) en vez de
cargarlo cada uno. Por defecto usa `EMBEDDINGS_PROVIDER=local`
(`sentence-transformers`, modelo multilingüe — el sistema está en español)
corriendo en CPU dentro del propio contenedor: sin llamadas de red y sin
límite de cuota, a costa de una imagen más pesada (trae `torch`) y de gastar
CPU/RAM del host en cada embed. Google/OpenAI siguen disponibles como
proveedor alternativo si se prefiere (`EMBEDDINGS_PROVIDER=google|openai` +
la key correspondiente) — pero ingesta y búsqueda siempre tienen que usar el
*mismo* modelo, por eso está centralizado en un solo lugar en vez de
configurarse por servicio.

## Monitoreo interno

Cada corrida del grafo:

- Queda trazada automáticamente en LangSmith (si `LANGCHAIN_TRACING_V2=true`
  y hay `LANGCHAIN_API_KEY`).
- El nodo `groundedness_check` le pide al mismo agente que evalúe si la
  respuesta está respaldada por el contexto recuperado; si el score cae bajo
  `GROUNDEDNESS_THRESHOLD`, la corrida queda marcada como posible
  alucinación.
- Se reporta a `monitoring_service` (agente usado, latencia, score,
  flagged, error, si usó el canal confidencial, tokens totales usados —
  extraídos de `usage_metadata` de LangChain, sumando la llamada de
  generación y la del juez de groundedness), visible en la pestaña
  "Monitoreo" de la UI (solo admin).

### Métricas clave definidas

| Métrica | Cómo se mide | Dónde se ve |
|---|---|---|
| Latencia | `latency_ms` por corrida, desde que llega el request hasta la respuesta | Tabla de "Corridas recientes" en Monitoreo, y traces de LangSmith |
| Tasa de alucinaciones | % de corridas con `flagged=true` (score de groundedness bajo `GROUNDEDNESS_THRESHOLD`) sobre el total | Métrica "Marcadas por baja confianza" en Monitoreo |
| Uso de tokens | `total_tokens` (`usage_metadata` de LangChain, sumado entre la llamada de generación y la del juez de groundedness) | Métrica "Tokens usados (total)" en Monitoreo, `GET /stats/tokens` |
| Uso por agente (fallback) | Conteo de corridas por `agent_used` | Gráfico de barras "Uso por agente" en Monitoreo |
| Tasa de error | % de corridas con `error` no nulo | Métrica "Con error" en Monitoreo |

## Tests

Ver [`tests/`](tests/) y las instrucciones de instalación en
[`requirements-dev.txt`](requirements-dev.txt). Correr con:

```bash
pip install -r requirements-dev.txt \
  -r services/auth_service/requirements.txt \
  -r services/agent_orchestrator_service/requirements.txt \
  -r services/confidential_mcp_server/requirements.txt \
  -r services/ingestion_service/requirements.txt \
  -r services/embedding_service/requirements.txt \
  -r services/monitoring_service/requirements.txt
pytest
```

## Smoke test end-to-end (manual)

Con el stack levantado (cualquiera de los dos [modos de ejecución](#modos-de-ejecución)):

1. **Ingesta pública**: colocar un PDF/Word/Excel con texto real (no un PDF
   escaneado — sin OCR no hay nada que extraer) en `data/docs/public/` y otro
   en `data/docs/internal/`, y pegarle `POST /reindex/public` a
   `ingestion_service` como admin (hay un botón en el panel de admin de la UI).
2. **Login y alta de usuarios**: entrar a `http://localhost:8501`, loguearse
   con el admin de arranque, crear un usuario `crew` desde "Gestión de
   usuarios".
3. **Filtro por rol (público vs. interno)**: sin loguearse, preguntar por
   contenido que solo está en `data/docs/internal/` → no debería aparecer en
   la respuesta ni en "Fuentes". Loguearse como `crew` y repetir la misma
   pregunta → sí debería aparecer.
4. **Canal confidencial**: colocar un documento en
   `data/confidential_docs/crew/`, pegarle `POST /reindex/confidential` a
   `ingestion_service` (mismo servicio, otra ruta), y preguntar algo que
   dispare las palabras clave del router (ej. "condiciones comerciales
   internas de este producto") logueado como `crew` → debería traer contexto
   de ese documento. Repetir sin login (público) → nunca debería aparecer, ni
   siquiera mencionarse.
5. **Acciones**: pedirle al chat "creá un ticket de soporte para consultar
   sobre el router X100" y confirmar que devuelve un número de ticket; como
   admin, preguntar por los tickets recientes (usa `list_recent_tickets`,
   admin-only).
6. **Fallback de agentes**: con una key de Gemini inválida a propósito,
   confirmar que el chat responde con el mensaje de "no hay agentes
   disponibles" en vez de un error 500 crudo.
7. **Monitoreo**: como admin, abrir "Monitoreo" y confirmar que las
   consultas anteriores aparecen con su latencia, agente usado y score de
   groundedness; si `LANGCHAIN_API_KEY` está seteada, confirmar que también
   aparecen como traces en LangSmith.

### Qué se verificó ya en este repo

La suite de `pytest` (91 tests al momento de escribir esto) corre en verde
contra las dependencias reales instaladas (`langchain` v1, `chromadb` v1,
`langgraph`, `mcp` v2, etc. — no versiones mockeadas). Además, el stack
completo se corrió de verdad **en los dos modos de ejecución**
(contenerizado con `docker-compose` y nativo con `run_local.sh`) y se probó
el flujo real de punta a punta en ambos: login, alta de usuarios, chat con
Gemini, fallback de agentes, MCP confidencial, groundedness, dashboard de
monitoreo y trazas en LangSmith. Los manifiestos de
[`infra/k8s`](infra/k8s/README.md) se validaron con `kustomize build` +
`kubeconform` contra el esquema real de K8s 1.29 (25/25 recursos válidos) —
no se aplicaron contra un cluster real. En el proceso se encontraron y
corrigieron varios problemas reales que vale la pena dejar documentados
(por si alguien pisa algo parecido):

- LangChain pasó a v1.x y movió `EnsembleRetriever` de `langchain.retrievers`
  a `langchain_classic.retrievers`.
- `passlib[bcrypt]` (sin mantenimiento) es incompatible con `bcrypt>=4.1` —
  `auth_service` usa `bcrypt` directamente.
- `monitoring_service` le faltaba `pyjwt` en su `requirements.txt` a pesar de
  necesitarlo (`common.fastapi_auth`) — solo se notó al buildear la imagen
  real, porque en un entorno de test compartido la dependencia ya estaba
  instalada por otro servicio.
- Los modelos de Gemini se renombran seguido (`gemini-1.5-flash` y
  `text-embedding-004` ya no existen) — se usan alias que Google mantiene
  vigentes (`gemini-flash-latest`) donde es posible.
- Los modelos Gemini más nuevos devuelven `message.content` como una lista de
  bloques en vez de un string plano — `libs/agents_core/message_utils.py`
  normaliza esto.
- `st.Page` infiere la URL de cada página del nombre del callable si no se
  especifica `url_path`; tres páginas con una función llamada `render` cada
  una colisionaban en la misma URL.
- Un rename masivo de paquetes (`app` → `auth_app`/`ui_app`/etc., para evitar
  colisiones de import entre servicios) se hizo con una regex que no cubría
  `from app import x` (solo `from app.x import y`) — se escaparon 4 imports.
- `embedding_service` importaba `ingestion_core.vector_store`, que a nivel de
  módulo hacía `from langchain_chroma import Chroma` aunque ese servicio solo
  necesita `get_embeddings()` — el import de Chroma se volvió perezoso
  (dentro de `get_vector_store()`) para no forzar esa dependencia ahí.
- Primer arranque de Streamlit en una máquina nueva: pide un email de forma
  interactiva por stdin, y corrido en background (`run_local.sh`) se queda
  colgado esperando una entrada que nunca llega — `run_local.sh` ya genera
  `~/.streamlit/credentials.toml` automáticamente para evitarlo.
- El SDK `mcp` pasó de v1.x a v2.0.0 y renombró `FastMCP` → `MCPServer` (con
  `host`/`port` movidos del constructor a `.run()`) y
  `streamablehttp_client` → `streamable_http_client` (que ahora yieldea una
  tupla de 2 en vez de 3) — `requirements.txt` quedó fijado a `mcp>=2.0,<3`
  para no repetir la sorpresa en el próximo build.

## Despliegue (ilustrativo)

No se desplegó a ningún proveedor ni cluster real. `infra/docker/*.Dockerfile`
+ `docker-compose.yml` son el artefacto "de verdad" (corren tal cual);
[`infra/iac/example`](infra/iac/example/README.md) muestra, a modo de
ejemplo, cómo llevar los mismos contenedores a Cloud Run (con notas de
cómo adaptar el patrón a AWS o Azure), y
[`infra/k8s`](infra/k8s/README.md) tiene el equivalente en manifiestos de
Kubernetes (Deployment + Service + HPA por servicio, NetworkPolicy
restringiendo quién puede llamar a `confidential-mcp-server`, Ingress solo
para `ui-service`) — validados con `kustomize build` + `kubeconform`
contra el esquema real de la API de K8s (25/25 recursos válidos), aunque
nunca se aplicaron contra un cluster.

## Limitaciones conocidas / extensiones futuras

- El router de `agent_orchestrator_service` usa heurísticas simples
  (palabras clave) para decidir si hace falta retrieval/canal confidencial;
  se puede reemplazar por un LLM router sin cambiar el resto del grafo. Ver
  [`orchestrator_app/nodes/router.py`](services/agent_orchestrator_service/orchestrator_app/nodes/router.py).
- El corpus BM25 se reconstruye leyendo toda la colección de Chroma (con
  cache de 5 minutos) — a escala grande conviene persistirlo aparte en vez
  de reconstruirlo. Ver [`libs/retrieval_core/hybrid.py`](libs/retrieval_core/hybrid.py).
- Los tools de acción (`check_product_stock`, `create_support_ticket`) son
  ilustrativos, pensados para mostrar el patrón de acciones gated por rol —
  extensibles a integraciones reales de negocio (ERP/CRM).
