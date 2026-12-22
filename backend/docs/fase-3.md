# Fase 3 — Vehículos y solicitudes de servicio

Esta fase añade dos microservicios nuevos y los expone a través del gateway:

- **vehicles-service**: registro de vehículos, filtros por estado y sucursal,
  edición de datos e historial de cambios de estado.
- **services-service**: solicitudes de lavado (`WASH`) y mantenimiento
  (`MAINTENANCE`) con una máquina de estados, permisos por organización y
  actualización automática del estado del vehículo.

El gateway sigue siendo el **único punto de entrada HTTP**. Ninguno de los dos
servicios nuevos publica puerto en el host y sus rutas `/internal/*` **no** se
exponen al exterior.

## Arquitectura

```text
Cliente HTTP
     │  Authorization: Bearer <access_token>
     ▼
gateway :8000
     ├── /api/users/* ────────▶ users-service ──────▶ PostgreSQL (users_db)
     ├── /api/vehicles/* ─────▶ vehicles-service ───▶ PostgreSQL (vehicles_db)
     ├── /api/services/* ─────▶ services-service ───▶ PostgreSQL (services_db)
     │                              │  HTTP interno
     │                              ├──▶ users-service   (vínculo ACTIVE)
     │                              └──▶ vehicles-service (estado del vehículo)
     └── /api/health ──────────▶ consulta los tres servicios
```

- El gateway valida el JWT y añade `X-User-Id`, `X-Org-Id` y `X-User-Role`.
  Los servicios nuevos **no** validan JWT: confían en esas cabeceras, igual que
  users-service.
- Todas las llamadas entre servicios propagan `X-Request-ID`, de modo que una
  misma petición se puede seguir en los logs de los cuatro componentes.
- services-service habla con users-service y vehicles-service por la red
  interna `nexus-network`, con un timeout corto (`INTERNAL_TIMEOUT_SECONDS`,
  por defecto 2 s).

## Modelo de datos

### vehicles_db

| Tabla | Columnas principales |
| --- | --- |
| `vehicles` | `id` (UUID), `organization_id`, `plate`, `brand`, `model`, `year`, `branch`, `status`, `created_at` |
| `vehicle_status_history` | `id`, `vehicle_id`, `from_status`, `to_status`, `changed_by`, `changed_at` |

- La placa es única **por organización** (`uq_vehicles_org_plate`).
- Estados del vehículo: `AVAILABLE`, `IN_SERVICE`, `IN_MAINTENANCE`,
  `OUT_OF_SERVICE`.
- Un vehículo nuevo empieza en `AVAILABLE`.

### services_db

| Tabla | Columnas principales |
| --- | --- |
| `service_requests` | `id`, `vehicle_id`, `requester_org_id`, `provider_org_id`, `type`, `status`, `notes`, `created_by`, `created_at`, `updated_at` |
| `service_status_history` | `id`, `service_request_id`, `from_status`, `to_status`, `changed_by`, `changed_at`, `comment` |

- Tipos: `WASH`, `MAINTENANCE`.
- Estados: `PENDING`, `ACCEPTED`, `IN_PROGRESS`, `COMPLETED`, `REJECTED`,
  `CANCELLED`.
- Un índice único parcial (`uq_service_requests_active_vehicle`) impide que un
  vehículo tenga más de una solicitud **activa** a la vez
  (`PENDING`, `ACCEPTED` o `IN_PROGRESS`). Además de la comprobación previa, el
  índice protege ante peticiones concurrentes.

## Máquina de estados

```mermaid
stateDiagram-v2
    [*] --> PENDING: POST /requests
    PENDING --> ACCEPTED: proveedor acepta
    PENDING --> REJECTED: proveedor rechaza
    PENDING --> CANCELLED: solicitante cancela
    ACCEPTED --> IN_PROGRESS: proveedor inicia
    ACCEPTED --> CANCELLED: solicitante cancela
    IN_PROGRESS --> COMPLETED: proveedor completa
    COMPLETED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

Cualquier otra transición devuelve **409 Conflict** con un mensaje del tipo
`Transición no permitida: PENDING → COMPLETED.`

### Efecto sobre el vehículo

| Transición de la solicitud | Estado del vehículo |
| --- | --- |
| `ACCEPTED` → `IN_PROGRESS` (WASH) | `IN_SERVICE` |
| `ACCEPTED` → `IN_PROGRESS` (MAINTENANCE) | `IN_MAINTENANCE` |
| `IN_PROGRESS` → `COMPLETED` | `AVAILABLE` |
| `PENDING` → `REJECTED` | `AVAILABLE` (si ya lo estaba, no hay cambio) |
| `PENDING`/`ACCEPTED` → `CANCELLED` | `AVAILABLE` |

El cambio de estado del vehículo se hace **primero** en vehicles-service y
después se confirma la transición en services_db. Si la confirmación local
fallara, se intenta compensar el estado anterior del vehículo de forma best
effort. Si vehicles-service no responde, la transición devuelve **503** y la
solicitud conserva su estado.

## Permisos

| Acción | Organización | Roles |
| --- | --- | --- |
| Crear solicitud | Solicitante (`requester`) | ADMIN, SUPERVISOR, OPERATOR |
| Cancelar solicitud | Solicitante | ADMIN, SUPERVISOR, OPERATOR |
| Aceptar / rechazar | Proveedora (`provider`) | ADMIN, SUPERVISOR, OPERATOR, TECHNICIAN |
| Iniciar / completar | Proveedora | ADMIN, SUPERVISOR, OPERATOR, TECHNICIAN |
| Crear / editar vehículo | Propietaria del vehículo | ADMIN, SUPERVISOR |
| Consultar vehículos e historial | Propietaria del vehículo | Cualquier rol autenticado |

Reglas adicionales:

- No se puede solicitar servicio a la propia organización (**400**).
- Debe existir un `organization_link` en estado `ACTIVE` entre solicitante y
  proveedor; si no, **403**.
- El vehículo debe pertenecer a la organización solicitante; si no, **404**.
- Solo se ve y se modifica lo propio: las consultas ajenas devuelven **404**.

## Endpoints (a través del gateway)

### Vehículos

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| POST | `/api/vehicles/vehicles` | ADMIN, SUPERVISOR | Crea un vehículo en la organización. |
| GET | `/api/vehicles/vehicles?status=&branch=` | Autenticado | Lista vehículos de la organización con filtros opcionales. |
| GET | `/api/vehicles/vehicles/{id}` | Autenticado | Detalle de un vehículo. |
| PATCH | `/api/vehicles/vehicles/{id}` | ADMIN, SUPERVISOR | Edita placa, marca, modelo, año o sucursal. |
| GET | `/api/vehicles/vehicles/{id}/history` | Autenticado | Historial de estados del vehículo. |

El `PATCH` público **no** cambia el estado: los cambios de estado solo se
realizan por el endpoint interno, para conservar el historial y la máquina de
estados.

### Solicitudes de servicio

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| POST | `/api/services/requests` | Solicitante: ADMIN, SUPERVISOR, OPERATOR | Crea una solicitud `PENDING`. |
| GET | `/api/services/requests?status=&vehicle_id=` | Autenticado (participantes) | Lista solicitudes donde participa la organización. |
| GET | `/api/services/requests/{id}` | Autenticado (participantes) | Detalle de la solicitud. |
| POST | `/api/services/requests/{id}/transition` | Según transición | Cambia de estado. |
| GET | `/api/services/requests/{id}/history` | Autenticado (participantes) | Historial de estados con comentarios. |

### Endpoints internos (no expuestos)

Estas rutas solo existen dentro de `nexus-network`; el gateway devuelve **404**
para cualquier `/internal/*`.

| Servicio | Método | Ruta |
| --- | --- | --- |
| users-service | GET | `/internal/organization-links/check?requester=&provider=` |
| vehicles-service | GET | `/internal/vehicles/{id}` |
| vehicles-service | PATCH | `/internal/vehicles/{id}/status` |

## Ejemplos de uso

Los ejemplos asumen que ya existe una organización `RENTAL` con su ADMIN y una
organización `WASH_CENTER`/`WORKSHOP`, y que se ha creado un vínculo entre
ambas.

### 1. Crear un vehículo

```bash
curl -s -X POST http://localhost:8000/api/vehicles/vehicles \
  -H "Authorization: Bearer $TOKEN_RENTAL" \
  -H "Content-Type: application/json" \
  -d '{
    "plate": "ABC-123",
    "brand": "Toyota",
    "model": "Corolla",
    "year": 2022,
    "branch": "Centro"
  }'
```

### 2. Crear una solicitud de lavado

```bash
curl -s -X POST http://localhost:8000/api/services/requests \
  -H "Authorization: Bearer $TOKEN_RENTAL" \
  -H "Content-Type: application/json" \
  -d '{
    "vehicle_id": "<uuid-del-vehiculo>",
    "provider_org_id": "<uuid-del-centro-de-lavado>",
    "type": "WASH",
    "notes": "Lavado exterior completo"
  }'
```

Respuesta `201`:

```json
{
  "id": "<uuid-solicitud>",
  "vehicle_id": "<uuid-vehiculo>",
  "requester_org_id": "<uuid-renta>",
  "provider_org_id": "<uuid-lavado>",
  "type": "WASH",
  "status": "PENDING",
  "notes": "Lavado exterior completo",
  "created_by": "<uuid-usuario>",
  "created_at": "...",
  "updated_at": "..."
}
```

### 3. Aceptar, iniciar y completar (proveedor)

```bash
# Aceptar
curl -s -X POST http://localhost:8000/api/services/requests/<id>/transition \
  -H "Authorization: Bearer $TOKEN_WASH" \
  -H "Content-Type: application/json" \
  -d '{"to_status": "ACCEPTED", "comment": "Recibido"}'

# Iniciar: el vehículo pasa a IN_SERVICE (WASH) o IN_MAINTENANCE (MAINTENANCE)
curl -s -X POST http://localhost:8000/api/services/requests/<id>/transition \
  -H "Authorization: Bearer $TOKEN_WASH" \
  -H "Content-Type: application/json" \
  -d '{"to_status": "IN_PROGRESS"}'

# Completar: el vehículo vuelve a AVAILABLE
curl -s -X POST http://localhost:8000/api/services/requests/<id>/transition \
  -H "Authorization: Bearer $TOKEN_WASH" \
  -H "Content-Type: application/json" \
  -d '{"to_status": "COMPLETED", "comment": "Listo"}'
```

### 4. Consultar el historial

```bash
curl -s http://localhost:8000/api/vehicles/vehicles/<id>/history \
  -H "Authorization: Bearer $TOKEN_RENTAL"

curl -s http://localhost:8000/api/services/requests/<id>/history \
  -H "Authorization: Bearer $TOKEN_RENTAL"
```

## Casos de error esperados

| Situación | Código |
| --- | --- |
| Transición no permitida (p. ej. `PENDING → COMPLETED`) | `409` |
| El vehículo ya tiene una solicitud activa | `409` |
| Placa duplicada en la organización | `409` |
| Sin vínculo `ACTIVE` con la proveedora | `403` |
| Rol insuficiente para la acción | `403` |
| Vehículo o solicitud de otra organización | `404` |
| users-service / vehicles-service no disponible | `503` |
| Ruta `/internal/*` a través del gateway | `404` |

## Pruebas

Las pruebas usan SQLite en memoria y dobles de los clientes HTTP internos, así
que no necesitan la infraestructura levantada:

```bash
# users-service (incluye el endpoint interno de vínculos)
docker build -f services/users-service/Dockerfile.test \
  -t nexus-users-service-test services/users-service
docker run --rm nexus-users-service-test pytest

# vehicles-service
docker build -f services/vehicles-service/Dockerfile.test \
  -t nexus-vehicles-service-test services/vehicles-service
docker run --rm nexus-vehicles-service-test pytest

# services-service
docker build -f services/services-service/Dockerfile.test \
  -t nexus-services-service-test services/services-service
docker run --rm nexus-services-service-test pytest

# gateway
docker build -f services/gateway/Dockerfile.test \
  -t nexus-gateway-test services/gateway
docker run --rm nexus-gateway-test pytest
```

Cubren, entre otros:

- transiciones válidas e inválidas (409),
- permisos por rol y por organización (403/404),
- aislamiento entre organizaciones,
- solicitud activa duplicada (409),
- vehículo de otra organización (404),
- falta de vínculo activo (403),
- fallo de un servicio interno (503) sin dejar datos inconsistentes,
- bloqueo de `/internal/*` en el gateway y propagación del request-id.

## Migraciones

Cada servicio aplica sus migraciones Alembic al arrancar
(`alembic upgrade head`):

```bash
docker compose exec vehicles-service alembic current
docker compose exec vehicles-service alembic history
docker compose exec services-service alembic current
docker compose exec services-service alembic history
```

- `services/vehicles-service/migrations/versions/0001_initial.py` crea
  `vehicles` y `vehicle_status_history`.
- `services/services-service/migrations/versions/0001_initial.py` crea
  `service_requests` y `service_status_history`, incluido el índice único
  parcial de solicitudes activas.

## Variables de entorno nuevas

| Variable | Defecto | Uso |
| --- | --- | --- |
| `VEHICLES_SERVICE_URL` | `http://vehicles-service:8000` | Gateway y services-service. |
| `SERVICES_SERVICE_URL` | `http://services-service:8000` | Gateway. |
| `INTERNAL_TIMEOUT_SECONDS` | `2` | Timeout de las llamadas internas de services-service. |

Las credenciales de PostgreSQL (`POSTGRES_USER`, `POSTGRES_PASSWORD`) y los
parámetros de conexión (`DB_*`) son los mismos que en las fases anteriores.
