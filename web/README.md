# Web de NEXUS FLEET

Aplicación en Angular 22 para administradores y supervisores. Por ahora permite
iniciar sesión y consultar los vehículos de la empresa, con filtros por estado,
sucursal y texto.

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
- La web ingresa con correo y contraseña de NEXUS FLEET. El ingreso con Firebase
  (`/v1/auth/firebase`) todavía no está en la web.

## Estructura

- `src/app/core`: sesión, token en cada petición, protección de rutas y modelos.
- `src/app/pages`: una página por archivo (`login`, `shell`, `vehicles`).
  `highway` es la autopista animada del inicio de sesión.

Las animaciones se apagan si el sistema pide reducir el movimiento.
En Windows: Configuración > Accesibilidad > Efectos visuales.
