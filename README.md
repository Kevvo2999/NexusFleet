# Nexus Automotive - CarWashManager

Sistema movil de gestion operativa de lavaderos de vehiculos.

## Autor original

Ricardo Jose Pinango Gonzalez.

Proyecto desarrollado originalmente para la gestion operativa de un negocio real, con anterioridad a su futura adaptacion academica.

## Tecnologias

- .NET MAUI
- C#
- XAML
- Arquitectura MVVM
- CommunityToolkit
- Firebase Authentication
- Cloud Firestore

## Funcionalidades

- Autenticacion de administradores y operadores.
- Gestion de empresas y trabajadores.
- Registro de trabajos de lavado.
- Gestion de entregas pendientes.
- Confirmacion de entregas mediante firma digital.
- Historial de trabajos.
- Correccion de registros con trazabilidad.
- Exportacion de reportes a Excel.

## Arquitectura

- Core: interfaces, servicios y componentes reutilizables.
- Data: entidades y repositorios.
- Features: modulos funcionales, vistas y ViewModels.
- Platforms: configuraciones por plataforma.
- Resources: estilos y recursos visuales.

## Configuracion local

Abrir CarWashManager.slnx en Visual Studio con la carga de trabajo .NET MAUI instalada.

Copiar FirebaseSettings.cs.example como FirebaseSettings.cs e introducir los valores del proyecto Firebase autorizado.

La configuracion de produccion no se incluye en el repositorio.

## Propiedad intelectual

Proyecto propietario. Todos los derechos reservados sobre el codigo original, sin perjuicio de los derechos y licencias de terceros.

Consultar LICENSE y COPYRIGHT.md.
