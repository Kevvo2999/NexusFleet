# NEXUS FLEET — Fase 2: usuarios y autenticación

## Objetivo

Implementar en **users-service** la gestión de organizaciones, usuarios y roles,
con autenticación JWT, y hacer que el **gateway** proteja las rutas antes de
reenviarlas.

## Alcance

Incluido:

- Modelo de datos con migraciones Alembic.
- Registro de organización + primer ADMIN.
- Login, refresh token y perfil.
- CRUD acotado de usuarios y vínculos entre organizaciones.
- Validación de JWT y saneamiento de cabeceras en el gateway.
- Pruebas automatizadas con pytest.

Excluido: otros microservicios, eventos RabbitMQ, WebSockets y clientes.

## Modelo de datos (`users_db`)

### `organizations`

| Columna | Tipo | Notas |
| --- | --- | --- |
| `id` | UUID | PK |
| `name` | VARCHAR(160) | Nombre comercial |
| `type` | VARCHAR(16) | `RENTAL`, `WASH_CENTER`, `WORKSHOP`, `FLEET_OPERATOR` |
| `is_active` | BOOLEAN | Por defecto `true` |
| `created_at` | TIMESTAMPTZ | Por defecto `now()` |

### `users`

| Columna | Tipo | Notas |
| --- | --- | --- |
| `id` | UUID | PK |
| `organization_id` | UUID | FK a `organizations` (CASCADE) |
| `full_name` | VARCHAR(160) | |
| `email` | VARCHAR(320) | Único en toda la plataforma, normalizado a minúsculas |
| `password_hash` | VARCHAR(255) | Argon2 |
| `role` | VARCHAR(16) | `ADMIN`, `SUPERVISOR`, `OPERATOR`, `TECHNICIAN` |
| `is_active` | BOOLEAN | Por defecto `true` |
| `created_at` | TIMESTAMPTZ | |

### `organization_links`

| Columna | Tipo | Notas |
| --- | --- | --- |
| `id` | UUID | PK |
| `requester_org_id` | UUID | FK a `organizations` |
| `provider_org_id` | UUID | FK a `organizations` |
| `status` | VARCHAR(8) | `ACTIVE`, `INACTIVE` |
| `created_at` | TIMESTAMPTZ | |

Restricción única sobre `(requester_org_id, provider_org_id)`.

Las migraciones están en `services/users-service/migrations/versions/` y se
aplican automáticamente al arrancar el contenedor (`alembic upgrade head`).

## API

Todas las rutas se consumen a través del gateway con el prefijo `/api/users`.

### Públicas

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/auth/register-organization` | Crea organización + primer usuario ADMIN. |
| POST | `/auth/login` | Devuelve access token (15 min) y refresh token (7 días). |
| POST | `/auth/refresh` | Renueva el access token a partir del refresh. |

### Protegidas

| Método | Ruta | Roles | Descripción |
| --- | --- | --- | --- |
| GET | `/me` | Todos | Perfil del usuario actual. |
| POST | `/users` | ADMIN | Crea usuario en su organización. |
| GET | `/users` | ADMIN, SUPERVISOR | Lista usuarios de su organización. |
| PATCH | `/users/{id}` | ADMIN | Cambia rol y/o `is_active`. |
| GET | `/organizations/me` | Todos | Organización del usuario. |
| POST | `/organization-links` | ADMIN | Vincula su organización con otra. |
| GET | `/organization-links` | Todos | Lista vínculos donde participa. |

## Flujo de autenticación

1. El cliente registra una organización. Se crea el ADMIN inicial con hash
   Argon2 y `email` único.
2. `POST /auth/login` valida las credenciales y devuelve:

   ```json
   {
     "access_token": "eyJ...",
     "refresh_token": "eyJ...",
     "token_type": "bearer",
     "expires_in": 900
   }
   ```

3. El cliente envía `Authorization: Bearer <access_token>` en cada petición
   protegida.
4. El gateway valida firma, expiración y `type = "access"`, y reenvía a
   users-service las cabeceras `X-User-Id`, `X-Org-Id` y `X-User-Role`.
5. `POST /auth/refresh` acepta únicamente tokens con `type = "refresh"`.

### Contenido del JWT

```json
{
  "sub": "<user_id>",
  "user_id": "<user_id>",
  "organization_id": "<organization_id>",
  "role": "ADMIN",
  "type": "access",
  "iat": 1765000000,
  "exp": 1765000900,
  "jti": "..."
}
```

El secreto se lee de `JWT_SECRET` (mínimo recomendado: 32 caracteres aleatorios).
Gateway y users-service deben compartir el mismo valor.

## Protección en el gateway

- Rutas públicas: `POST auth/register-organization`, `POST auth/login`,
  `POST auth/refresh` y `GET health`.
- Cualquier otra ruta bajo `/api/users` exige un access token válido.
- Antes de reenviar, el gateway **elimina** `X-User-Id`, `X-Org-Id` y
  `X-User-Role` si vienen del cliente.
- Después de validar el JWT, inyecta esas cabeceras con los valores del token.
- Si el token falta, está expirado, tiene firma inválida o es un refresh token,
  responde `401` sin contactar a users-service.

Esto evita que un cliente se atribuya otro usuario, organización o rol enviando
cabeceras manualmente.

## Aislamiento entre organizaciones

- Todas las consultas de usuarios y vínculos se filtran por la organización
  autenticada.
- `GET /users` solo devuelve usuarios de la propia organización.
- `PATCH /users/{id}` devuelve `404` si el usuario pertenece a otra organización,
  sin revelar su existencia.
- `POST /organization-links` usa siempre la organización del ADMIN autenticado
  como `requester_org_id`.
- El servicio valida además que el `user_id` de las cabeceras pertenezca a la
  organización indicada y que el usuario y la organización estén activos.

## Errores

| Código | Uso |
| --- | --- |
| `400` | Vínculo de una organización consigo misma. |
| `401` | Sin token, token inválido/expirado, credenciales incorrectas o identidad inválida. |
| `403` | Rol insuficiente. |
| `404` | Recurso inexistente o de otra organización. |
| `409` | Email duplicado o vínculo ya existente. |
| `422` | Error de validación Pydantic (sin eco del valor recibido). |

Los errores de login son genéricos: no distinguen entre email inexistente y
contraseña incorrecta.

## Ejemplos

### Registro

```bash
curl -s -X POST http://localhost:8000/api/users/auth/register-organization \
  -H "Content-Type: application/json" \
  -d '{
    "organization_name": "Renta Norte",
    "organization_type": "RENTAL",
    "full_name": "Admin Norte",
    "email": "admin@renta-norte.example.com",
    "password": "ClaveSegura123"
  }'
```

Respuesta `201`:

```json
{
  "organization": {
    "id": "…",
    "name": "Renta Norte",
    "type": "RENTAL",
    "is_active": true,
    "created_at": "…"
  },
  "user": {
    "id": "…",
    "organization_id": "…",
    "full_name": "Admin Norte",
    "email": "admin@renta-norte.example.com",
    "role": "ADMIN",
    "is_active": true,
    "created_at": "…"
  }
}
```

### Login y perfil

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/users/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@renta-norte.example.com","password":"ClaveSegura123"}' \
  | jq -r .access_token)

curl -s http://localhost:8000/api/users/me \
  -H "Authorization: Bearer $TOKEN"
```

### Crear un OPERATOR

```bash
curl -s -X POST http://localhost:8000/api/users/users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Operador Uno",
    "email": "operador@renta-norte.example.com",
    "password": "ClaveSegura123",
    "role": "OPERATOR"
  }'
```

### Actualizar rol o estado

```bash
curl -s -X PATCH http://localhost:8000/api/users/users/<user_id> \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"role":"TECHNICIAN","is_active":false}'
```

### Vincular organizaciones

```bash
curl -s -X POST http://localhost:8000/api/users/organization-links \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"provider_org_id":"<uuid-del-taller>"}'
```

## Pruebas

```bash
# users-service
docker build -f services/users-service/Dockerfile.test \
  -t nexus-users-service-test services/users-service
docker run --rm nexus-users-service-test pytest

# gateway
docker build -f services/gateway/Dockerfile.test \
  -t nexus-gateway-test services/gateway
docker run --rm nexus-gateway-test pytest
```

Las pruebas de users-service usan SQLite en memoria; las del gateway usan un
doble del cliente HTTP. No requieren contenedores de infraestructura.

Casos cubiertos:

- Registro de organización y ADMIN.
- Email duplicado (`409`).
- Login correcto e incorrecto con mensaje genérico.
- Refresh válido y rechazo de un access token como refresh.
- Acceso sin identidad (`401`).
- OPERATOR no puede crear ni listar usuarios (`403`).
- SUPERVISOR puede listar pero no crear (`403`).
- Aislamiento de usuarios y organizaciones entre A y B.
- Vínculos: creación, duplicado (`409`), auto-vínculo (`400`) y permisos.
- Gateway: token ausente, expirado o de tipo refresh (`401`).
- Gateway: cabeceras falsificadas sustituidas por las del JWT.

## Decisiones

| Decisión | Motivo |
| --- | --- |
| Argon2 en lugar de bcrypt | Hash moderno, recomendado y sin límite de 72 bytes. |
| PyJWT | API simple, validación explícita de `exp` y `type`. |
| Enum no nativo (`native_enum=False`) | Compatible con PostgreSQL y con SQLite en pruebas. |
| `Uuid` portable de SQLAlchemy | Mismo modelo funciona en ambos motores. |
| Migraciones al arrancar | Evita un paso manual y mantiene el compose autocontenido. |
| Proxy manual en el gateway | Permite sanear cabeceras y validar el token antes de reenviar. |
| Autorización con el rol de la base de datos | Un token antiguo no conserva privilegios tras un cambio de rol. |
| users-service sin puerto en el host | Cumple que los servicios internos no sean accesibles desde fuera. |

## Criterios de aceptación

| Criterio | Resultado |
| --- | --- |
| Registrar organización, login y `/me` con token | ✅ |
| OPERATOR recibe `403` al crear usuarios | ✅ |
| ADMIN de A no ve usuarios de B | ✅ |
| `X-User-Role` falsificado ignorado por el gateway | ✅ |
| Pruebas pytest de users-service | ✅ 15 pasadas |
| Pruebas pytest del gateway | ✅ 7 pasadas |
| `docker compose up --build` funcional | ✅ 5 contenedores `healthy` |
| Migraciones Alembic aplicadas | ✅ `0001_initial` |
| Gateway tolera users-service detenido | ✅ `/health` 200, proxy 503 |
