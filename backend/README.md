# NEXUS FLEET

Plataforma distribuida para conectar empresas de renta de vehículos con centros
de lavado y talleres mecánicos.

Este repositorio contiene las **Fases 1, 2 y 3**:

- **Fase 1:** monorepo, PostgreSQL con una base por servicio, RabbitMQ, MinIO,
  API Gateway y users-service.
- **Fase 2:** organizaciones, usuarios y roles en users-service, autenticación
  JWT y protección de rutas en el gateway.
- **Fase 3:** vehicles-service y services-service con solicitudes de lavado y
  mantenimiento, máquina de estados, endpoints internos y exposición segura a
  través del gateway.

> **Fuera de alcance:** RabbitMQ como bus de eventos, notificaciones,
> WebSockets, incidencias, multimedia y clientes web/móvil.

## Arquitectura

```text
Cliente HTTP
     │  Authorization: Bearer <access_token>
     ▼
gateway :8000
     ├── /v1/usuarios, /v1/auth ▶ users-service ──────▶ PostgreSQL (users_db)
     ├── /v1/vehiculos ───────▶ vehicles-service ───▶ PostgreSQL (vehicles_db)
     ├── /v1/ordenes ─────────▶ services-service ───▶ PostgreSQL (services_db)
     │                              │  HTTP interno (X-Request-ID)
     │                              ├──▶ users-service   (vínculo ACTIVE)
     │                              └──▶ vehicles-service (estado del vehículo)
     └── /v1/salud ──────────▶ consulta los tres servicios
```

El gateway valida el JWT y añade `X-User-Id`, `X-Org-Id` y `X-User-Role` en
todas las rutas protegidas.

RabbitMQ (panel :15672) y MinIO (consola :9001) quedan disponibles para fases
futuras.

El gateway es el único punto de entrada HTTP. **users-service no publica puerto
en el host**: solo es accesible desde la red interna `nexus-network`. El gateway
elimina cualquier cabecera de identidad enviada por el cliente y solo reenvía
las que proceden de un JWT válido.

El gateway genera (o reutiliza) un `request-id` y lo propaga a users-service.
Los logs de ambos servicios son JSON y comparten ese identificador.

## Estructura del repositorio

```text
nexus-fleet/
├── services/
│   ├── gateway/                  # FastAPI: salud, /v1/salud y proxies autenticados
│   │   ├── app/
│   │   │   ├── core/             # configuración, logging, middleware y JWT
│   │   │   ├── routers/          # endpoints y proxies por servicio
│   │   │   ├── services/         # cliente HTTP genérico hacia microservicios
│   │   │   └── main.py
│   │   ├── tests/                # pruebas de protección, proxies y bloqueo interno
│   │   ├── Dockerfile
│   │   ├── Dockerfile.test
│   │   └── requirements.txt
│   ├── users-service/            # FastAPI: dominio de usuarios y autenticación
│   │   ├── app/
│   │   │   ├── core/             # configuración, BD, seguridad, dependencias
│   │   │   ├── models/           # organizaciones, usuarios y vínculos
│   │   │   ├── schemas/          # modelos Pydantic
│   │   │   ├── services/         # lógica de aplicación
│   │   │   ├── routers/          # endpoints públicos e internos
│   │   │   └── main.py
│   │   ├── migrations/           # migraciones Alembic
│   │   ├── tests/                # pruebas con pytest
│   │   ├── alembic.ini
│   │   ├── Dockerfile
│   │   ├── Dockerfile.test
│   │   └── requirements.txt
│   ├── vehicles-service/         # FastAPI: vehículos e historial de estados
│   │   ├── app/                  # core, models, schemas, services, routers
│   │   ├── migrations/
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   ├── Dockerfile.test
│   │   └── requirements.txt
│   └── services-service/         # FastAPI: solicitudes y máquina de estados
│       ├── app/                  # incluye clientes HTTP internos
│       ├── migrations/
│       ├── tests/
│       ├── Dockerfile
│       ├── Dockerfile.test
│       └── requirements.txt
├── infra/
│   ├── postgres/init/01-create-databases.sql
│   └── README.md
├── docs/
│   ├── fase-1.md
│   ├── fase-2.md
│   └── fase-3.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Requisitos

- Docker Desktop con Docker Compose v2+.
- Puertos libres en el host: `8000`, `5433`, `5672`, `15672`, `9000` y `9001`
  (todos configurables en `.env`).
- No hace falta instalar Python ni PostgreSQL en el host.

> El puerto de PostgreSQL en el host es **5433** por defecto para evitar
> conflictos con una instalación local en 5432. Dentro de Docker los servicios
> siguen usando el puerto estándar 5432.

> **Nota sobre MinIO:** MinIO dejó de publicar imágenes oficiales en Docker Hub.
> El compose usa `coollabsio/minio`, una imagen construida desde el código fuente
> oficial de la misma versión, con la API S3 y la consola web sin cambios.

## Configuración

1. Copia el archivo de ejemplo:

   **PowerShell (Windows):**

   ```powershell
   Copy-Item .env.example .env
   ```

   **Bash (Linux/macOS/Git Bash):**

   ```bash
   cp .env.example .env
   ```

2. Abre `.env` y cambia los valores que empiezan con `cambia_...`. El archivo
   `.env` está en `.gitignore` y **nunca debe subirse al repositorio**.

   En especial, genera un `JWT_SECRET` largo y aleatorio. Gateway y
   users-service comparten ese secreto para firmar y validar los tokens.

## Arranque

Desde la raíz del proyecto:

```bash
docker compose up --build -d
```

La primera vez puede tardar unos minutos porque descarga imágenes e instala
dependencias. users-service aplica automáticamente las migraciones de Alembic
(`alembic upgrade head`) antes de arrancar.

Comprueba el estado de los contenedores (los healthchecks aparecen como
`healthy`):

```bash
docker compose ps
```

## Flujo de uso

### 1. Registrar una organización y su primer ADMIN

```bash
curl -s -X POST http://localhost:8000/v1/auth/registro \
  -H "Content-Type: application/json" \
  -d '{
    "organization_name": "Renta Norte",
    "organization_type": "RENTAL",
    "full_name": "Admin Norte",
    "email": "admin@renta-norte.example.com",
    "password": "ClaveSegura123"
  }'
```

PowerShell:

```powershell
$body = @{
  organization_name = "Renta Norte"
  organization_type = "RENTAL"
  full_name         = "Admin Norte"
  email             = "admin@renta-norte.example.com"
  password          = "ClaveSegura123"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://localhost:8000/v1/auth/registro `
  -ContentType "application/json" -Body $body
```

Tipos de organización: `RENTAL`, `WASH_CENTER`, `WORKSHOP`, `FLEET_OPERATOR`.
El usuario creado recibe el rol `ADMIN`.

### 2. Iniciar sesión

```bash
curl -s -X POST http://localhost:8000/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@renta-norte.example.com","password":"ClaveSegura123"}'
```

Respuesta:

```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 900
}
```

- Access token: **15 minutos**.
- Refresh token: **7 días**.

### 3. Llamar a una ruta protegida

```bash
TOKEN="eyJ..."

curl -s http://localhost:8000/v1/usuarios/yo \
  -H "Authorization: Bearer $TOKEN"
```

PowerShell:

```powershell
$headers = @{ Authorization = "Bearer $TOKEN" }
Invoke-RestMethod http://localhost:8000/v1/usuarios/yo -Headers $headers
```

### 4. Renovar el access token

```bash
curl -s -X POST http://localhost:8000/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"eyJ..."}'
```

## Endpoints (a través del gateway)

Todas las rutas, incluidas las de incidentes, lavadero, avisos y monitoreo, están en
[docs/rutas-v1.md](docs/rutas-v1.md).

### Usuarios y organizaciones

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| POST | `/v1/auth/registro` | Público | Crea la organización y su primer ADMIN. |
| POST | `/v1/auth/login` | Público | Devuelve access y refresh token. |
| POST | `/v1/auth/refresh` | Público | Renueva el access token. |
| GET | `/v1/usuarios/yo` | Autenticado | Perfil del usuario actual. |
| POST | `/v1/usuarios` | ADMIN | Crea un usuario en la propia organización. |
| GET | `/v1/usuarios` | ADMIN, SUPERVISOR | Lista usuarios de la propia organización. |
| PATCH | `/v1/usuarios/{id}` | ADMIN | Cambia rol y/o activa-desactiva. |
| GET | `/v1/organizaciones/mia` | Autenticado | Organización del usuario actual. |
| GET | `/v1/sucursales?active=` | Autenticado | Sucursales de su organización. |
| POST | `/v1/sucursales` | ADMIN | Crea una sucursal. |
| PATCH | `/v1/sucursales/{id}` | ADMIN | Renombra, da de baja o reactiva. |
| POST | `/v1/vinculos` | ADMIN | Vincula su organización con otra. |
| GET | `/v1/vinculos` | Autenticado | Lista los vínculos de su organización. |

### Vehículos

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| POST | `/v1/vehiculos` | ADMIN, SUPERVISOR | Crea un vehículo en la organización. |
| GET | `/v1/vehiculos?status=&branch_id=` | Autenticado | Lista vehículos con filtros opcionales. |
| GET | `/v1/vehiculos/{id}` | Autenticado | Detalle del vehículo. |
| PATCH | `/v1/vehiculos/{id}` | ADMIN, SUPERVISOR | Edita datos del vehículo (no el estado). |
| GET | `/v1/vehiculos/{id}/historial` | Autenticado | Historial de estados. |

Estados de vehículo: `AVAILABLE`, `IN_SERVICE`, `IN_MAINTENANCE`,
`OUT_OF_SERVICE`.

### Órdenes de servicio

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| POST | `/v1/ordenes` | Solicitante: ADMIN, SUPERVISOR, OPERATOR | Crea una solicitud `PENDING`. |
| GET | `/v1/ordenes?status=&vehicle_id=` | Autenticado | Lista solicitudes donde participa la organización. |
| GET | `/v1/ordenes/{id}` | Autenticado | Detalle de la solicitud. |
| POST | `/v1/ordenes/{id}/transicion` | Según transición | Cambia de estado con `{"to_status": "...", "comment": "..."}`. |
| GET | `/v1/ordenes/{id}/historial` | Autenticado | Historial de estados con comentarios. |

Tipos: `WASH`, `MAINTENANCE`. Estados: `PENDING`, `ACCEPTED`, `IN_PROGRESS`,
`COMPLETED`, `REJECTED`, `CANCELLED`.

Transiciones permitidas: `PENDING → ACCEPTED`, `PENDING → REJECTED`,
`PENDING → CANCELLED`, `ACCEPTED → IN_PROGRESS`, `ACCEPTED → CANCELLED`,
`IN_PROGRESS → COMPLETED`. Cualquier otra devuelve **409**.

Roles disponibles: `ADMIN`, `SUPERVISOR`, `OPERATOR`, `TECHNICIAN`.
Estados de vínculo: `ACTIVE`, `INACTIVE`.

Las rutas internas (`/internal/*`) de los microservicios **no** se exponen: el
gateway solo reenvía los recursos de `/v1` que conoce y responde `404` al resto.

### Ejemplos de administración

Crear un usuario (solo ADMIN):

```bash
curl -s -X POST http://localhost:8000/v1/usuarios \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Operador Uno",
    "email": "operador@renta-norte.example.com",
    "password": "ClaveSegura123",
    "role": "OPERATOR"
  }'
```

Cambiar rol o desactivar:

```bash
curl -s -X PATCH http://localhost:8000/v1/usuarios/<user_id> \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"role":"TECHNICIAN","is_active":false}'
```

Crear un vínculo con un taller o centro de lavado:

```bash
curl -s -X POST http://localhost:8000/v1/vinculos \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"provider_org_id":"<uuid-de-la-otra-organizacion>"}'
```

### Flujo completo de la Fase 3

1. La organización `RENTAL` crea una sucursal y un vehículo en ella:

   ```bash
   curl -s -X POST http://localhost:8000/v1/sucursales \
     -H "Authorization: Bearer $TOKEN_RENTAL" \
     -H "Content-Type: application/json" \
     -d '{"name":"Centro"}'

   curl -s -X POST http://localhost:8000/v1/vehiculos \
     -H "Authorization: Bearer $TOKEN_RENTAL" \
     -H "Content-Type: application/json" \
     -d '{"plate":"ABC-123","brand":"Toyota","model":"Corolla","year":2022,"branch_id":"<suc-...>"}'
   ```

2. Crea una solicitud de lavado indicando el vehículo y la organización
   proveedora (debe existir un vínculo `ACTIVE`):

   ```bash
   curl -s -X POST http://localhost:8000/v1/ordenes \
     -H "Authorization: Bearer $TOKEN_RENTAL" \
     -H "Content-Type: application/json" \
     -d '{
       "vehicle_id":"<uuid-vehiculo>",
       "provider_org_id":"<uuid-lavado>",
       "type":"WASH",
       "notes":"Lavado exterior"
     }'
   ```

3. La organización proveedora acepta, inicia y completa:

   ```bash
   curl -s -X POST http://localhost:8000/v1/ordenes/<id>/transicion \
     -H "Authorization: Bearer $TOKEN_WASH" \
     -H "Content-Type: application/json" \
     -d '{"to_status":"ACCEPTED","comment":"Recibido"}'

   curl -s -X POST http://localhost:8000/v1/ordenes/<id>/transicion \
     -H "Authorization: Bearer $TOKEN_WASH" \
     -H "Content-Type: application/json" \
     -d '{"to_status":"IN_PROGRESS"}'

   curl -s -X POST http://localhost:8000/v1/ordenes/<id>/transicion \
     -H "Authorization: Bearer $TOKEN_WASH" \
     -H "Content-Type: application/json" \
     -d '{"to_status":"COMPLETED","comment":"Listo"}'
   ```

Al iniciar un `WASH`, el vehículo pasa a `IN_SERVICE`; al completar vuelve a
`AVAILABLE`. Para `MAINTENANCE`, el estado intermedio es `IN_MAINTENANCE`. El
historial del vehículo refleja cada cambio y el de la solicitud guarda el
comentario de cada transición.

## Seguridad

1. Las contraseñas se almacenan con **Argon2**; nunca se guardan ni se registran
   en claro.
2. Los JWT se firman con `JWT_SECRET` e incluyen `user_id`, `organization_id`,
   `role`, `type`, `iat` y `exp`. El gateway valida firma, expiración y tipo.
3. El gateway **elimina siempre** las cabeceras `X-User-Id`, `X-Org-Id` y
   `X-User-Role` enviadas por el cliente. Solo reenvía las que obtiene del JWT.
4. Los tres microservicios confían en esas cabeceras y filtran **todas** las
   consultas por la organización del usuario autenticado.
5. El login devuelve un error genérico tanto si el email no existe como si la
   contraseña es incorrecta.
6. Ningún microservicio publica puerto en el host; solo el gateway puede
   alcanzarlos. Las rutas `/internal/*` nunca se reenvían.
7. Los errores de validación no incluyen el valor recibido, para no reenviar
   contraseñas en la respuesta.
8. services-service exige un vínculo `ACTIVE` y comprueba que el vehículo
   pertenece al solicitante antes de crear una solicitud. Las llamadas internas
   usan timeouts cortos y propagan el `X-Request-ID`.

## Cómo comprobar que todo funciona

### Salud del gateway

```bash
curl http://localhost:8000/health
```

```json
{"status":"ok","service":"gateway","request_id":"..."}
```

### Salud de un solo servicio

El detalle de cada servicio no se expone por el gateway. Se puede consultar
desde dentro de la red de Docker:

```bash
docker compose exec vehicles-service python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
docker compose exec services-service python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
```

O usar el estado agregado público que se describe a continuación.

### Estado agregado

```bash
curl http://localhost:8000/v1/salud
```

Devuelve `200` si los tres microservicios están sanos o `503` con
`"status": "degraded"` indicando cuál falla.

### Máquina de estados y reglas de negocio

```bash
# Transición no permitida: 409 (PENDING -> COMPLETED)
curl -i -X POST http://localhost:8000/v1/ordenes/<id>/transicion \
  -H "Authorization: Bearer $TOKEN_PROVIDER" \
  -H "Content-Type: application/json" \
  -d '{"to_status":"COMPLETED"}'

# Segunda solicitud activa para el mismo vehículo: 409
curl -i -X POST http://localhost:8000/v1/ordenes \
  -H "Authorization: Bearer $TOKEN_REQUESTER" \
  -H "Content-Type: application/json" \
  -d '{"vehicle_id":"<id>","provider_org_id":"<org-...>","type":"WASH"}'

# Organización sin vínculo ACTIVE: 403
# Ruta interna a través del gateway: 404
curl -i http://localhost:8000/v1/internal/vehicles/<id> \
  -H "Authorization: Bearer $TOKEN"
```

### Rutas protegidas

```bash
# Sin token: 401
curl -i http://localhost:8000/v1/usuarios/yo

# Con token: 200
curl -i http://localhost:8000/v1/usuarios/yo -H "Authorization: Bearer $TOKEN"
```

### Aislamiento entre organizaciones

1. Registra dos organizaciones con emails distintos.
2. Inicia sesión con el ADMIN de la organización A.
3. `GET /v1/usuarios` solo devuelve usuarios de A.
4. `PATCH /v1/usuarios/<id-de-B>` devuelve `404`.

### Suplantación de rol

El gateway ignora `X-User-Role` enviado por el cliente. Con un token de
`OPERATOR`, esta petición sigue devolviendo `403` aunque el cliente intente
enviar `X-User-Role: ADMIN`:

```bash
curl -i -X POST http://localhost:8000/v1/usuarios \
  -H "Authorization: Bearer $TOKEN_OPERATOR" \
  -H "X-User-Role: ADMIN" \
  -H "Content-Type: application/json" \
  -d '{"full_name":"Intruso","email":"intruso@example.com","password":"ClaveSegura123","role":"ADMIN"}'
```

### Propagación del request-id

```bash
curl -i -H "X-Request-ID: prueba-123" http://localhost:8000/v1/salud
```

La respuesta incluye `X-Request-ID: prueba-123` y el mismo valor aparece en los
logs de gateway y users-service:

```bash
docker compose logs gateway users-service | Select-String "prueba-123"
```

El mismo mecanismo se aplica a vehículos y solicitudes, incluidas las llamadas
internas de services-service:

```bash
curl -i -H "X-Request-ID: prueba-456" \
  http://localhost:8000/v1/ordenes \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"vehicle_id":"<id>","provider_org_id":"<org-...>","type":"WASH"}'

docker compose logs gateway users-service vehicles-service services-service \
  | Select-String "prueba-456"
```

### Tolerancia a fallos del gateway

```bash
docker compose stop users-service

curl -i http://localhost:8000/health           # 200
curl -i http://localhost:8000/v1/salud        # 503, estado degraded

docker compose start users-service
```

## Pruebas

Las pruebas de todos los servicios usan SQLite en memoria y dobles de los
clientes HTTP, así que **no necesitan la infraestructura levantada**.

### users-service

```bash
docker build -f services/users-service/Dockerfile.test \
  -t nexus-users-service-test services/users-service

docker run --rm nexus-users-service-test pytest
```

Cubre: registro, login, refresh, acceso sin identidad (401), rol insuficiente
(403), aislamiento entre organizaciones, vínculos y comprobación interna de
vínculos.

### vehicles-service

```bash
docker build -f services/vehicles-service/Dockerfile.test \
  -t nexus-vehicles-service-test services/vehicles-service

docker run --rm nexus-vehicles-service-test pytest
```

Cubre: creación, placa única por organización, permisos, filtros, aislamiento
entre organizaciones, endpoints internos e historial de estados.

### services-service

```bash
docker build -f services/services-service/Dockerfile.test \
  -t nexus-services-service-test services/services-service

docker run --rm nexus-services-service-test pytest
```

Cubre: ciclo completo, transiciones inválidas (409), permisos por rol y
organización, solicitud activa duplicada (409), falta de vínculo (403),
vehículo de otra organización (404), fallos de servicios internos (503) y
compensación de estado.

### gateway

```bash
docker build -f services/gateway/Dockerfile.test \
  -t nexus-gateway-test services/gateway

docker run --rm nexus-gateway-test pytest
```

Cubre: token ausente/expirado/de tipo incorrecto (401), inyección de cabeceras
desde el JWT, descarte de cabeceras falsificadas por el cliente, proxies de los
tres servicios, bloqueo de `/internal/*` y salud agregada.

## Migraciones

Cada microservicio aplica sus migraciones al arrancar (`alembic upgrade head`).
Para inspeccionarlas o ejecutarlas manualmente:

```bash
docker compose exec users-service alembic current
docker compose exec vehicles-service alembic current
docker compose exec services-service alembic current

docker compose exec users-service alembic history
docker compose exec vehicles-service alembic history
docker compose exec services-service alembic history
```

Las migraciones viven en `services/<servicio>/migrations/versions/`:

- users-service: `organizations`, `users` y `organization_links`.
- vehicles-service: `vehicles` y `vehicle_status_history`.
- services-service: `service_requests` y `service_status_history` (incluye el
  índice único parcial de solicitudes activas por vehículo).

## Logs y request-id

```bash
docker compose logs -f gateway users-service vehicles-service services-service
```

Cada línea es un JSON con `timestamp`, `level`, `service`, `request_id`,
`message` y campos de contexto como `method`, `path`, `status_code` o
`duration_ms`. Para seguir una petición concreta, usa el `X-Request-ID` que
devuelve el gateway o el que envíes en la petición.

## RabbitMQ, MinIO y bases de datos

- Panel de RabbitMQ: <http://localhost:15672>
  Usuario y contraseña: `RABBITMQ_DEFAULT_USER` / `RABBITMQ_DEFAULT_PASS`.
- Consola de MinIO: <http://localhost:9001>
  Usuario y contraseña: `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`.
- API S3 de MinIO: <http://localhost:9000>.

```bash
docker compose exec postgres psql -U nexus_admin -d postgres -c "\l"
```

Deben aparecer `users_db`, `vehicles_db`, `services_db`, `incidents_db` y
`notifications_db` (además de las bases internas de PostgreSQL). Sustituye
`nexus_admin` si cambiaste `POSTGRES_USER`.

## Detener y reiniciar

```bash
# Detener contenedores sin borrar datos
docker compose down

# Detener y borrar volúmenes (reinicia las bases y vuelve a aplicar el init)
docker compose down -v
```

El script `infra/postgres/init/01-create-databases.sql` solo se ejecuta cuando
el volumen de PostgreSQL está vacío. Las tablas de users-service se recrean al
arrancar gracias a Alembic.

## Solución de problemas

| Síntoma | Causa probable | Solución |
| --- | --- | --- |
| `port is already allocated` | Otro proceso usa el puerto del host | Cambia el puerto correspondiente en `.env` y vuelve a arrancar. |
| `Define POSTGRES_USER en .env` | Falta el archivo `.env` | Copia `.env.example` a `.env`. |
| `Define JWT_SECRET en .env` | Falta el secreto JWT | Añade `JWT_SECRET` a `.env` y reinicia. |
| users-service reinicia en bucle | No puede conectar a `users_db` o falló una migración | Revisa `docker compose logs users-service postgres`. |
| `401` con un token recién emitido | Gateway y users-service usan secretos JWT distintos | Comprueba que ambos reciben el mismo `JWT_SECRET`. |
| `403` en rutas de administración | El usuario no es ADMIN en la base de datos | Revisa su rol con `GET /v1/usuarios/yo`. |
| El panel de RabbitMQ o MinIO no abre | Contenedor aún iniciando | Espera a que `docker compose ps` los muestre `healthy`. |
| Las bases no aparecen | El volumen ya existía antes del script | Ejecuta `docker compose down -v` y vuelve a levantar. |

## Documentación adicional

- [`docs/fase-1.md`](docs/fase-1.md): infraestructura, request-id y decisiones.
- [`docs/fase-2.md`](docs/fase-2.md): modelo de datos, API, seguridad JWT y
  ejemplos de uso.
- [`docs/fase-3.md`](docs/fase-3.md): vehículos, solicitudes de servicio,
  máquina de estados y endpoints internos.
- [`infra/README.md`](infra/README.md): bases de datos e infraestructura.
