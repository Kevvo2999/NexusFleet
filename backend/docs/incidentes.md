# Incidentes (iteración 3)

`incidents-service` registra daños, fallas y accidentes de un vehículo, con
fotos o videos. Participan la empresa dueña, el proveedor de la orden (si el
reporte nace de una orden) y el taller al que la dueña lo derive. Para cualquier
otra empresa el incidente no existe (404).

## Estados

| De | A | Quién |
|---|---|---|
| `REPORTED` | `IN_REVIEW` | Administrador, supervisor o técnico de una empresa participante |
| `IN_REVIEW` | `RESOLVED` | Los mismos |
| `RESOLVED` | `CLOSED`, o `IN_REVIEW` para reabrirlo | Administrador o supervisor de la dueña |
| `REPORTED`, `IN_REVIEW` | `DISMISSED` | Administrador o supervisor de la dueña |

Repetir un cambio ya aplicado devuelve el mismo resultado sin emitir otro evento.
Un cambio no permitido responde 409 e indica el estado actual.

## Bloqueo del vehículo

Un incidente de gravedad `HIGH` o `CRITICAL` deja el vehículo en
`OUT_OF_SERVICE` hasta que se cierra o se descarta. Es una saga coreografiada:
`vehicles-service` escucha `incidente.*` en la cola `nexus.vehiculos.incidentes`
y guarda un bloqueo por incidente en `vehicle_blocks`.

- Los eventos repetidos o tardíos se descartan por la versión del incidente.
- Con varios incidentes graves, el vehículo se libera al cerrar el último.
- Si estaba en un lavado o en el taller, se deja terminar. Al completarse la
  orden queda fuera de servicio en lugar de disponible.

El bloqueo llega por eventos, así que tarda un instante después del reporte.

## Fotos y videos

1. El cliente calcula el SHA-256 y anuncia el archivo.
2. Recibe una URL firmada de 10 minutos y lo sube directo a MinIO, que rechaza
   el archivo si el tamaño o el hash no coinciden.
3. Confirma la subida y la evidencia pasa a `READY`.

Se admiten JPG, PNG, WEBP, HEIC, MP4 y MOV (iPhone) de hasta 50 MB. Se guardan como
`{org-id}/blobs/{sha256}.<ext>`. Si la empresa dueña ya tiene ese archivo, no se
vuelve a subir. Para usarlo desde un celular, define `MINIO_PUBLIC_URL` en `.env`
con la IP del PC.

## API (a través del gateway, con access token)

Todas las rutas empiezan por `/v1/incidentes`.

| Método y ruta | Uso |
|---|---|
| `POST /` | Reportar. Acepta `Idempotency-Key` |
| `GET /`, `GET /{id}` | Consultar |
| `POST /{id}/derivacion` | Derivar a un taller vinculado: `{"workshop_org_id"}` |
| `POST /{id}/transicion` | Cambiar el estado: `{"to_status", "comment"}` |
| `GET /{id}/historial` | Historial de estados |
| `POST /{id}/diagnosticos`, `GET /{id}/diagnosticos` | Diagnósticos: se agregan, no se editan. Acepta `Idempotency-Key` |
| `POST /{id}/evidencias`, `GET /{id}/evidencias` | Anunciar un archivo o listar los que hay |
| `GET /{id}/evidencias/{evidencia}` | Una evidencia, con su enlace temporal de descarga |
| `POST /{id}/evidencias/{evidencia}/confirmacion` | Confirmar la subida |

## Eventos

`incidente.reportado`, `incidente.derivado`, `incidente.estado-cambiado`,
`incidente.diagnostico-agregado` e `incidente.evidencia-agregada`.

## Pruebas

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-incidentes.ps1 -Resiliencia
```
