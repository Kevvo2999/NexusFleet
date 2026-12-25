-- Se ejecuta una sola vez, cuando el volumen de PostgreSQL se inicializa.
-- Crea una base independiente por cada microservicio de NEXUS FLEET.
-- En fases posteriores cada servicio tendrá sus propias tablas y migraciones.

CREATE DATABASE users_db;
CREATE DATABASE vehicles_db;
CREATE DATABASE services_db;
CREATE DATABASE incidents_db;
CREATE DATABASE notifications_db;
CREATE DATABASE monitoring_db;
