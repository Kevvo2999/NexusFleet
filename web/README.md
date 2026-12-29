# Web de NEXUS FLEET

Aplicación en Angular 22 para administradores y supervisores de la empresa de
renta, el lavadero y el taller.

| Página         | Qué permite                                                                                                                                          |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Tablero        | Flota por estado, órdenes en columnas, incidentes abiertos y actividad, en vivo                                                                      |
| Vehículos      | Buscar y filtrar, registrar, editar y ver la ficha con su historial                                                                                  |
| Órdenes        | Pedir un lavado o mantenimiento, cambiar su estado, registrar el trabajo, entregar con firma, corregir con un motivo y descargar el reporte en Excel |
| Incidentes     | Reportar, subir fotos y videos, diagnosticar, derivar a un taller, resolver y cerrar                                                                 |
| Administración | Usuarios y roles, sucursales, trabajadores y empresas vinculadas. El supervisor consulta y el administrador cambia                                   |
| Avisos         | Un aviso por cada cambio en órdenes e incidentes, con el total sin leer en el menú                                                                   |

## Usarla con Docker

Desde `backend/`:

```powershell
docker compose up -d --build web
```

Queda en <http://localhost:4200>. El puerto se cambia con `WEB_PORT` en `.env`.
No hace falta instalar Node.js. nginx sirve la web y reenvía `/v1` y `/ws` al
gateway, así que el navegador usa un solo origen y no se necesita CORS.

Para probarla y crear una empresa de ejemplo:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\probar-web.ps1 -Abrir
```

## Desarrollo

Con Node.js 22.22.3 o 24.15 en adelante y el backend encendido:

```powershell
npm ci
npm start    # http://localhost:4200, con recarga automática
npm test
```

`npm start` usa el mismo puerto que el contenedor: detén antes `web` con
`docker compose stop web`.

## Sesión

- El access token vive solo en memoria. El refresh token se guarda en
  `sessionStorage`: la sesión sigue al recargar y termina al cerrar la pestaña.
- Cuando el access token caduca (15 minutos), se renueva y la petición se repite.
- Si el servidor rechaza la renovación, la web vuelve a la pantalla de ingreso.
  Si solo está caído, conserva la sesión.
- También se puede ingresar con Google a través de Firebase. Firebase solo dice
  quién es la persona; la empresa y el rol salen de NEXUS FLEET. El correo de
  Google debe ser el mismo con el que un administrador registró al usuario.

## Activar el ingreso con Google

1. En la [consola de Firebase](https://console.firebase.google.com), abre
   Authentication, pestaña de métodos de acceso, y activa Google.
2. En Authentication, Configuración, Dominios autorizados, comprueba que esté
   `localhost`. Si no, agrégalo.
3. En Configuración del proyecto, General, copia el ID del proyecto y la clave
   web (`apiKey`) de la app web. Si no hay una app web, créala ahí mismo.
4. Ponlos en `backend/.env` y vuelve a levantar los servicios:

```
FIREBASE_PROJECT_ID=el-id-del-proyecto
FIREBASE_WEB_API_KEY=la-clave-web
```

La clave web no es secreta: el navegador la recibe siempre. Sin ella, el botón no
aparece y el resto funciona igual. Con `npm start` el botón tampoco aparece.

## Tiempo real

- Al entrar se leen las listas por REST. Después, cada cambio llega por
  `/ws/v1/estados` y la web vuelve a leer solo el elemento que cambió.
- Todo lleva versión: una respuesta o un evento atrasado nunca reemplaza a uno
  más nuevo.
- Si la conexión se corta, la web lo avisa y reintenta con esperas cada vez más
  largas. Al volver pide lo ocurrido desde el último cambio que vio.
- Si Monitoreo está caído, el resto de la web sigue funcionando y aparece el
  botón Actualizar.

## Fotos y videos

El navegador los sube y los lee directo de MinIO con direcciones temporales. Al
arrancar, nginx permite esa dirección en su política de contenido a partir de
`MINIO_PUBLIC_URL` (por defecto, `http://localhost:9000`). Los navegadores solo
permiten calcular la huella del archivo desde `https` o `localhost`: abierta por
la IP de la red, la web muestra las fotos pero no puede subirlas.

## Estructura

- `src/app/core`: sesión, tiempo real, datos compartidos, reglas y modelos.
- `src/app/ui`: piezas que usan varias páginas.
- `src/app/pages`: una página por archivo. `shell` es el marco con sesión y
  `landing`, la entrada pública, con el inicio de sesión (`login`) a la vista.

El estilo común (colores, botones, campos, paneles y etiquetas de estado) está en
`src/styles.css`. Los íconos son de Lucide.

Las animaciones se apagan si el sistema pide reducir el movimiento.
En Windows: Configuración > Accesibilidad > Efectos visuales.
