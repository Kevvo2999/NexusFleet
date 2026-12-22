# Infraestructura

Recursos de infraestructura compartidos por los servicios.

## PostgreSQL

`postgres/init/01-create-databases.sql` se monta en
`/docker-entrypoint-initdb.d` y crea las cinco bases de datos de la plataforma:

| Base de datos  | Microservicio previsto |
| -------------- | ---------------------- |
| `users_db`     | Usuarios               |
| `vehicles_db`  | Vehículos              |
| `services_db`  | Servicios              |
| `incidents_db` | Incidentes             |
| `notifications_db` | Notificaciones     |

> El script solo se ejecuta cuando el volumen `postgres_data` está vacío. Si se
> modifica, hay que recrear el volumen con `docker compose down -v` para que se
> vuelva a aplicar.

## RabbitMQ y MinIO

En la Fase 1 se usan las imágenes oficiales sin configuración adicional. El
panel de administración de RabbitMQ y la consola web de MinIO quedan accesibles
desde el navegador con las credenciales definidas en `.env`.
