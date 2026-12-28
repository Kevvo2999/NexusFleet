# Funciones del lavadero

Funciones de la app original que se conservan en `services-service`:
trabajadores, entrega con firma, correcciones con trazabilidad y reporte en
Excel. Sirven igual para un taller.

## Recorrido de una orden

1. El proveedor acepta, inicia y completa la orden, como hasta ahora.
2. Registra el trabajo: quién lo hizo, qué servicio, el color del vehículo y si
   lleva silla para bebé. Puede hacerlo o editarlo desde que acepta la orden
   hasta que la entrega.
3. Entrega el vehículo con la firma de quien lo recibe. Una orden `COMPLETED`
   sin `delivered_at` está pendiente de entrega.
4. Después de la firma, los datos solo cambian con una corrección.

Los estados de la orden no cambian. La entrega es un dato aparte, porque el
documento de diseño define la orden hasta "finalizada".

## Reglas

| Función | Reglas |
|---|---|
| Trabajadores | Los gestionan administradores y supervisores. No tienen cuenta. El nombre no se repite dentro de la empresa. Se dan de baja, no se borran |
| Entrega | La hace cualquier usuario del proveedor. Exige el trabajo registrado y la firma (PNG de hasta 300 KB) |
| Correcciones | Administrador o supervisor del proveedor, con un motivo. Guardan el valor anterior y el nuevo. La firma no se puede cambiar |
| Reporte | Administrador o supervisor de cualquiera de las dos empresas, con las órdenes en las que participa |

## Fallas

- La firma se guarda en MinIO (bucket `nexus-firmas`) **antes** de registrar la
  entrega. Si MinIO no responde, la respuesta es 503 y el vehículo sigue
  pendiente. Nunca queda una entrega sin firma.
- Repetir una entrega o una corrección ya aplicada (`Idempotency-Key`) no la
  duplica.
- Si MinIO falla al generar el reporte, sale con "Firma no disponible".
- El reporte admite hasta 500 órdenes y un año, para responder dentro del plazo
  del gateway.

## API (a través del gateway, con access token)

Todas las rutas empiezan por `/api/services`.

| Método y ruta | Uso |
|---|---|
| `GET /workers?active=` | Trabajadores de la empresa |
| `POST /workers` | Registrar: `{"full_name"}` |
| `PATCH /workers/{id}` | Renombrar, dar de baja o reactivar: `{"full_name", "is_active"}` |
| `GET /requests?status=COMPLETED&delivered=false` | Pendientes de entrega |
| `PUT /requests/{id}/work` | `{"worker_id", "service", "vehicle_color", "has_baby_seat"}` |
| `POST /requests/{id}/delivery` | `{"signer_name", "signer_type", "signature_png"}`. El tipo es `COMPANY_EMPLOYEE` u `OWNER` y la firma va en base64 |
| `GET /requests/{id}/signature` | Imagen de la firma |
| `POST /requests/{id}/corrections` | `{"reason"}` y los datos que cambian. Acepta `Idempotency-Key` |
| `GET /requests/{id}/corrections` | Correcciones, de la más antigua a la más reciente |
| `GET /reports/orders.xlsx?from=&to=&organization_id=` | Reporte en Excel. La empresa es opcional |

## Eventos

`orden.trabajo-registrado`, `orden.entregada` y `orden.corregida`. No llevan
nombres de trabajadores ni de quien firma, para no copiar datos personales en
otros servicios. Los dos últimos generan avisos para ambas empresas.

## Prueba

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-lavadero.ps1 -Resiliencia -Abrir
```
