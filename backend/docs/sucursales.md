# Sucursales

La sucursal es una entidad del servicio Usuarios (Tabla 20 del documento de
diseño), con identificador `suc-<UUIDv7>` y ruta `/v1/sucursales`.

## Reglas

- El nombre puede cambiar y solo es único dentro de su empresa (regla R4). No
  distingue mayúsculas ni espacios repetidos.
- El vehículo guarda solo `branch_id`, nunca el nombre (regla R3). Así, renombrar
  una sucursal no obliga a tocar sus vehículos. La web y el móvil obtienen los
  nombres de `/v1/sucursales`.
- Todos los usuarios de la empresa las consultan y solo un ADMIN las cambia. Las
  de otra empresa responden 404.
- No se borran: se dan de baja. Sus vehículos la conservan, pero no admite
  vehículos nuevos.
- Al registrar un vehículo o cambiarlo de sucursal, vehicles-service consulta a
  users-service. Si no responde, devuelve 503. El resto de operaciones de
  vehículos no depende de esa consulta.

## Vehículos anteriores

Antes la sucursal era un texto dentro del vehículo. Al arrancar,
vehicles-service pide a users-service la sucursal de cada texto, que se crea si
no existe, y completa `branch_id`. "Quito Norte" y "quito norte" de una misma
empresa quedan como una sola sucursal.

El proceso se reintenta hasta terminar y no repite lo ya hecho. Mientras tanto,
`branch_id` aparece como nulo en los vehículos pendientes. El texto original se
conserva en la columna `branch` de `vehicles_db`. Cada vehículo vinculado publica
`vehiculo.actualizado`, y así se actualiza Monitoreo.

## Prueba

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-sucursales.ps1
```
