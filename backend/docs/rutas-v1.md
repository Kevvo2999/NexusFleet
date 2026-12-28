# Rutas `/v1` e identificadores

Aplica la Sección 5 del documento de diseño: rutas `/v1/<recurso>` (Tablas 19 y
20) e identificadores `<prefijo>-<UUIDv7>`. Reemplaza a las rutas `/api/...`, que
ya no existen.

## Cómo funciona

- El gateway mira el primer segmento después de `/v1/` y reenvía la petición al
  servicio dueño de ese recurso. La lista es cerrada: todo lo demás, incluidas
  las rutas `/internal/*`, responde 404.
- Cada servicio publica las mismas rutas que ve el cliente.
- Los nombres de los campos JSON no cambian (`vehicle_id`, `status`...).

## Identificadores

| Prefijo | Entidad | Prefijo | Entidad |
|---|---|---|---|
| `org` | Organización | `evd` | Evidencia |
| `usr` | Usuario | `ntf` | Notificación |
| `suc` | Sucursal | | |
| `veh` | Vehículo | `evt` | Evento |
| `ord` | Orden de servicio | `cor` | Correlación de una petición |
| `inc` | Incidente | `ins` | Instancia de un servicio |

El documento no define prefijo para otras entidades. Se usan `lnk` (vínculo),
`hst` (historial), `wrk` (trabajador) y `dev` (dispositivo).

- La API solo acepta el identificador completo. Uno sin prefijo, o con el de otra
  entidad, responde 422.
- En usuarios, vehículos, órdenes e incidentes, PostgreSQL guarda el UUID nativo
  (16 bytes) y el servicio añade el prefijo, que es constante en cada columna.
- Los registros anteriores conservan su UUID, que es versión 4, con el prefijo
  delante. Los nuevos usan la versión 7. Un identificador nunca cambia de UUID.
- Las proyecciones de Monitoreo y los avisos se convierten con una migración al
  arrancar. No tiene marcha atrás.
- Las sesiones abiertas y los eventos en cola con el formato anterior se siguen
  aceptando.

## Rutas

### Usuarios

| Ruta | Uso |
|---|---|
| `POST /v1/auth/registro` | Crear la empresa y su primer administrador |
| `POST /v1/auth/login`, `/firebase`, `/refresh` | Iniciar y renovar la sesión |
| `GET /v1/usuarios/yo` | Perfil propio |
| `GET`, `POST /v1/usuarios` | Usuarios de la empresa |
| `GET`, `PATCH /v1/usuarios/{usr-id}` | Un usuario de la empresa |
| `GET /v1/organizaciones/mia` | Empresa propia |
| `GET /v1/organizaciones/{org-id}` | La propia o una vinculada |
| `GET`, `POST /v1/sucursales` | Sucursales de la empresa. Filtro `?active=` |
| `GET`, `PATCH /v1/sucursales/{suc-id}` | Consultar, renombrar, dar de baja o reactivar |
| `GET`, `POST /v1/vinculos` | Vínculos entre empresas |

### Vehículos

| Ruta | Uso |
|---|---|
| `GET`, `POST /v1/vehiculos` | Listar y registrar. Filtros `?status=` y `?branch_id=` |
| `GET`, `PATCH /v1/vehiculos/{veh-id}` | Consultar y editar |
| `GET /v1/vehiculos/{veh-id}/historial` | Cambios de estado |

### Órdenes y lavadero

| Ruta | Uso |
|---|---|
| `GET`, `POST /v1/ordenes` | Listar y solicitar |
| `GET /v1/ordenes/{ord-id}` | Consultar |
| `POST /v1/ordenes/{ord-id}/transicion` | Cambiar el estado |
| `GET /v1/ordenes/{ord-id}/historial` | Cambios de estado |
| `PUT /v1/ordenes/{ord-id}/trabajo` | Quién hizo el trabajo y qué hizo |
| `POST /v1/ordenes/{ord-id}/entrega` | Entregar con firma |
| `GET /v1/ordenes/{ord-id}/firma` | Imagen de la firma |
| `GET`, `POST /v1/ordenes/{ord-id}/correcciones` | Correcciones |
| `GET`, `POST /v1/trabajadores`, `PATCH /v1/trabajadores/{wrk-id}` | Trabajadores |
| `GET /v1/reportes/ordenes.xlsx` | Reporte en Excel |

### Incidentes

| Ruta | Uso |
|---|---|
| `GET`, `POST /v1/incidentes` | Listar y reportar |
| `GET /v1/incidentes/{inc-id}` | Consultar |
| `POST /v1/incidentes/{inc-id}/transicion` | Cambiar el estado |
| `POST /v1/incidentes/{inc-id}/derivacion` | Derivar a un taller |
| `GET /v1/incidentes/{inc-id}/historial` | Cambios de estado |
| `GET`, `POST /v1/incidentes/{inc-id}/diagnosticos` | Diagnósticos |
| `GET`, `POST /v1/incidentes/{inc-id}/evidencias` | Fotos y videos |
| `GET /v1/incidentes/{inc-id}/evidencias/{evd-id}` | Una evidencia |
| `POST /v1/incidentes/{inc-id}/evidencias/{evd-id}/confirmacion` | Confirmar la subida |

### Avisos, monitoreo y salud

| Ruta | Uso |
|---|---|
| `GET /v1/notificaciones`, `GET /v1/notificaciones/{ntf-id}` | Avisos |
| `POST /v1/notificaciones/leidas`, `POST /v1/notificaciones/{ntf-id}/leida` | Marcar como leídos |
| `GET`, `POST /v1/dispositivos`, `DELETE /v1/dispositivos/{dev-id}` | Teléfonos con push |
| `GET /v1/monitoreo/resumen` | Estado actual |
| `GET /v1/monitoreo/cambios?since=` | Cambios desde un cursor |
| `wss /ws/v1/estados` | Tiempo real |
| `GET /v1/salud` | Estado de los servicios. Público |

## Diferencias que quedan con el documento

- La edición no usa todavía `If-Match`.
- La comunicación interna es HTTP, no gRPC.

## Prueba

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-rutas.ps1
```
