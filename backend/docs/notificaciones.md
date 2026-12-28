# Notificaciones (iteración 2, paso 3)

`notifications-service` escucha los eventos `orden.*` e `incidente.*` de RabbitMQ
y crea un aviso para cada empresa que participa: solicitante y proveedor de la
orden, y además el taller si el incidente se le derivó.
Además envía un push a los teléfonos de esa empresa, salvo al de quien hizo el
cambio.

## Garantías

| Situación | Qué ocurre |
|---|---|
| El evento llega repetido | La bandeja de entrada (`processed_events`) lo descarta: un solo aviso |
| El push falla | Se reintenta a 1, 10 y 60 s, solo en los teléfonos que faltan |
| Se agotan los reintentos | El evento queda en `nexus.notificaciones.eventos.dlq` y el envío como `FAILED` |
| El servicio está caído | Los eventos esperan en RabbitMQ y se procesan al volver |
| La app se desinstaló | FCM responde `UNREGISTERED` y el teléfono se da de baja |

El aviso guardado nunca se repite. El push es "al menos una vez": si el servicio
se cae justo después de que FCM acepte un envío, puede repetirse. En Android se
usa la misma etiqueta para que el segundo reemplace al primero.

## API (a través del gateway, con access token)

| Método y ruta | Uso |
|---|---|
| `GET /api/notifications/notifications?unread=&before=&limit=` | Avisos de la empresa y total sin leer |
| `POST /api/notifications/notifications/{id}/read` | Marcar uno como leído (por usuario) |
| `POST /api/notifications/notifications/read-all` | Marcar todos como leídos |
| `POST /api/notifications/devices` | Registrar el token de FCM: `{"token", "platform"}` |
| `GET /api/notifications/devices` | Teléfonos del usuario |
| `DELETE /api/notifications/devices/{id}` | Quitar un teléfono (al cerrar sesión) |

## Push simulado o real

Sin credenciales el envío es simulado y queda como `SIMULATED`. Para usar FCM,
guarda la clave de la cuenta de servicio de Firebase en
`backend/secrets/firebase/service-account.json` y reinicia el servicio. La
carpeta `secrets/` está en `.gitignore`: **esa clave nunca se sube a Git**.

## Pruebas

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-notificaciones.ps1 -Resiliencia -Dlq
```

Para devolver a la cola lo que haya en la `.dlq`, una vez corregida la causa:

```powershell
docker exec nexus-notifications-service python -m app.events.redrive
```
