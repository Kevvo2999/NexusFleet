# App móvil de NEXUS FLEET

Aplicación en Flutter para operadores y técnicos. Permite ver las órdenes de la
empresa y cambiar su estado, registrar el trabajo, entregar el vehículo con
firma, reportar incidentes con fotos y videos, atenderlos y recibir avisos, con
o sin conexión.

## Usarla con Docker

Con el backend encendido, desde `movil/`:

```powershell
docker compose up -d --build
```

Queda en <http://localhost:4300>. El puerto se cambia con la variable
`MOVIL_PORT`. No hace falta instalar Flutter: la primera compilación lo descarga
y tarda varios minutos; las siguientes, alrededor de uno.

Para probarla con cuentas y órdenes de ejemplo:

```powershell
powershell -ExecutionPolicy Bypass -File .\probar-movil.ps1
```

## Abrirla en el iPhone

1. Conecta el iPhone al mismo wifi que el PC.
2. Abre en Safari la dirección que muestra el script, por ejemplo
   `http://192.168.1.50:4300`.
3. Compartir > Agregar a pantalla de inicio. Se abre a pantalla completa.

Si no carga, en Windows revisa que la red wifi esté marcada como **Privada**
(Configuración > Red e Internet > Wi-Fi > Propiedades) y que el firewall permita
a Docker Desktop en redes privadas.

## Trabajo sin conexión

- Las órdenes se guardan en el teléfono y se ven sin red.
- Los cambios de estado, el trabajo y las entregas firmadas se guardan primero en
  una cola local y se ven al instante. Se envían en el mismo orden, con
  reintentos espaciados.
- Si la respuesta se pierde, el reintento recibe un 409. La app consulta la orden
  y, si el cambio ya estaba hecho, lo da por enviado. No se duplica. El trabajo y la
  entrega se repiten sin riesgo: el servidor reconoce los mismos datos.
- Si el servidor tiene otro estado (por ejemplo, la otra empresa canceló), gana
  el servidor. La app avisa y descarta los cambios que dependían de ese.
- Un reporte de incidente se guarda con sus fotos y videos (IndexedDB en el
  navegador) y se envía con una `Idempotency-Key`: reintentar no lo duplica.
- Primero se envían los datos y después los archivos. Si MinIO está caído, el
  incidente se registra igual y los archivos esperan en el teléfono.
- La lista de trabajadores se descarga al ingresar, para poder registrar un
  trabajo sin red.
- Cerrar sesión borra las órdenes, los incidentes y los avisos guardados, pero no
  la cola: se envía cuando la misma persona vuelve a ingresar.

En el navegador, la app debe estar abierta antes de perder la red: sin HTTPS,
Safari no permite guardarla para abrirla sin conexión.

## Trabajo, entrega y avisos

Desde que se acepta la orden se puede registrar quién hizo el trabajo, el
servicio y el color del vehículo. Al finalizarla queda **Por entregar**, y se
cierra cuando alguien la recibe y firma. Después de la firma, solo un
administrador o supervisor corrige los datos, desde la web.

La pestaña **Avisos** muestra los de notifications-service. Con la app abierta,
una solicitud nueva o un incidente derivado también se anuncia en pantalla. Los
avisos con la app cerrada (push) todavía no están: el iPhone los exige por HTTPS.

## Fotos y videos

Se admiten hasta 6 archivos por reporte, de 50 MB cada uno. El tipo se reconoce
por el contenido, no por el nombre.

La app sube y baja los archivos con los enlaces firmados de MinIO, pero a través
de `/objetos/` en su misma dirección. nginx los reenvía con el host original, que
forma parte de la firma. Por eso no hace falta cambiar `MINIO_PUBLIC_URL` ni abrir
el puerto 9000 al teléfono.

## Tiempo real

La app escucha `/ws/v1/estados`. Cada aviso solo hace que pida todo de
nuevo, así un aviso perdido o repetido no deja datos incorrectos. Se reconecta
sola y se actualiza al volver a la app.

## Diseño

La app comparte con la web los colores, la tipografía, los nombres de los estados
y los íconos (Lucide). Los valores están en `lib/core/theme.dart`; las pantallas
los usan por nombre y no escriben medidas propias. Lo que se confirma deslizando
también se puede tocar, para quien no pueda deslizar.

## Desarrollo

Con Flutter 3.50.4:

```powershell
flutter pub get
flutter analyze
flutter test
```

- `lib/core`: sesión, cliente de la API, modelos y colores.
- `lib/data`: órdenes, incidentes y avisos, con su cola sin conexión, y tiempo
  real.
- `lib/pages` y `lib/widgets`: pantallas y piezas visuales.

Todavía no se generan las carpetas `android/` e `ios/`: compilar para iPhone
exige una Mac con Xcode. El código es el mismo.
