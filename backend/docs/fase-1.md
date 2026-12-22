# NEXUS FLEET — Fase 1: fundación

Documentación técnica de la Fase 1. El objetivo es tener la infraestructura y el
esqueleto de servicios funcionando con un solo comando, sin lógica de negocio.

## Arquitectura de la fase

```mermaid
flowchart LR
    Cliente(["Cliente HTTP"]) -->|":8000"| GW["gateway\nFastAPI"]
    GW -->|"/api/users/*"| US["users-service\nFastAPI :8000"]
    GW -.->|"GET /health"| US
    US -->|"SELECT 1"| PG[("postgres:16\nusers_db")]
    RMQ[("RabbitMQ\n:15672")] -.->|"fases futuras"| US
    MINIO[("MinIO\n:9001")] -.->|"fases futuras"| US
```

Todos los contenedores comparten la red `nexus-network`. Solo el gateway se
considera punto de entrada para los clientes. A partir de la Fase 2,
users-service **no publica puerto en el host**: solo es accesible desde la red
interna a través del gateway.

## Puertos del host

| Servicio        | Puerto | Uso                                  |
| --------------- | ------ | ------------------------------------ |
| gateway         | 8000   | API HTTP y `/docs`                   |
| users-service   | —      | Interno en `nexus-network` (sin host)|
| PostgreSQL      | 5433   | Cliente SQL local (mapeado a 5432)   |
| RabbitMQ        | 5672   | AMQP                                 |
| RabbitMQ        | 15672  | Panel de administración              |
| MinIO           | 9000   | API S3                               |
| MinIO           | 9001   | Consola web                          |

Los puertos son configurables desde `.env`.

## Capas de users-service

```
services/users-service/app/
├── core/       # configuración, logging, base de datos y middleware
├── models/     # Base declarativa de SQLAlchemy (sin modelos de negocio aún)
├── schemas/    # modelos Pydantic de entrada/salida
├── services/   # lógica de aplicación (comprobación de salud)
├── routers/    # endpoints HTTP
└── main.py     # creación de la app y ciclo de vida
```

`GET /health` ejecuta `SELECT 1` contra `users_db`. Al arrancar, el servicio
reintenta la conexión varias veces porque PostgreSQL puede tardar más que
FastAPI en estar listo; si se agotan los intentos, el contenedor termina y
Docker lo reinicia.

## Capas del gateway

```
services/gateway/app/
├── core/       # configuración, logging y middleware de request-id
├── routers/    # salud y proxy de usuarios
├── services/   # cliente HTTP hacia users-service
└── main.py     # creación de la app y ciclo de vida
```

El gateway no comparte código con users-service: cada servicio es independiente
y puede desplegarse por separado.

## Request-id

1. El middleware del gateway lee `X-Request-ID` o genera un UUID.
2. Guarda el valor en un `ContextVar`, lo incluye en los logs JSON y lo devuelve
   en la respuesta.
3. Al reenviar `/api/users/*`, agrega `X-Request-ID` a la petición hacia
   users-service.
4. El middleware de users-service reutiliza ese identificador en sus propios
   logs y en la respuesta.

Así se puede seguir una petición completa buscando el mismo `request_id` en los
logs de ambos servicios.

## Manejo de fallos

- El gateway atrapa errores de conexión y timeouts de `httpx` y responde `503`
  con un JSON que incluye `detail` y `request_id`.
- Si users-service se detiene, el gateway sigue atendiendo `/health` y
  `/api/health`; este último reporta `degraded`.
- users-service solo depende de PostgreSQL. RabbitMQ y MinIO se levantan de
  forma independiente y no bloquean el arranque de los servicios de la fase.

## Decisiones de la fase

| Decisión | Motivo |
| -------- | ------ |
| Proxy manual con `httpx` en lugar de un API Gateway externo | Mantiene el stack simple y permite propagar el request-id y controlar el 503. |
| Una instancia de PostgreSQL con cinco bases | Cumple "una base por servicio" sin cinco contenedores en la fase inicial. |
| Logging JSON con la librería estándar | Evita dependencias extra y deja los logs listos para agregadores. |
| Imagen `coollabsio/minio` | MinIO dejó de publicar imágenes oficiales; esta se compila desde su código fuente. |
| `SecretStr` para la contraseña de PostgreSQL | Evita que la contraseña aparezca al imprimir la configuración. |
| Sin modelos de negocio, autenticación ni eventos | Fuera del alcance de la Fase 1. |

## Criterios de aceptación

- [x] `docker compose up --build` levanta todos los contenedores.
- [x] `GET http://localhost:8000/health` responde `200`.
- [x] `GET http://localhost:8000/api/users/health` responde `200` a través del gateway.
- [x] Al detener users-service, el gateway sigue vivo y responde `503` en la ruta proxy.
- [x] RabbitMQ (`:15672`) y MinIO (`:9001`) son accesibles.
