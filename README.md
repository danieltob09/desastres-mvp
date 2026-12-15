# Plataforma de visualización y análisis de desastres naturales

Proyecto de investigación orientado a la gestión de información
sobre comunidades afectadas por desastres naturales.

## Objetivo

Centralizar información territorial, desastres, afectaciones,
necesidades y ayudas humanitarias para facilitar su consulta,
seguimiento y administración.

## Arquitectura

Monolito modular compuesto por React, FastAPI y PostgreSQL.

```mermaid
flowchart TD
    U[Usuario] --> F[React]
    F -->|HTTP JSON JWT| A[FastAPI]
    A --> S[Servicios y validaciones]
    S -->|Psycopg| P[(PostgreSQL)]
```

## Tecnologías

| Tecnología | Versión validada |
|---|---|
| Python | 3.13.5 |
| PostgreSQL | 18.6 |
| FastAPI | 0.156.0 |
| Psycopg | 3.3.6 |
| Pydantic | 2.14.1 |
| React | 19.3.1 |
| Vite | 8.3.4 |
| Node.js | 24.14.0 |
| npm | 11.9.0 |

## Módulos administrativos

- Desastres.
- Comunidades.
- Afectaciones.
- Organizaciones.
- Recursos.
- Necesidades.
- Ayudas.
- Asignaciones humanitarias.

## Características técnicas

- 29 operaciones REST.
- 17 tablas relacionales.
- 11 migraciones SQL principales.
- Autenticación JWT.
- Autorización basada en roles (RBAC).
- Validación mediante Pydantic.
- Integridad referencial y semántica.
- Control de concurrencia y sobreasignaciones.
- Precisión decimal mediante Decimal, NUMERIC y BigInt.
- Estados dinámicos de necesidades por cobertura verificada.
- Pruebas automatizadas con aislamiento de laboratorio.

## Estructura del repositorio

| Directorio | Responsabilidad |
|---|---|
| backend | API y lógica de negocio |
| frontend | Interfaz de usuario |
| database | Esquema SQL y datos territoriales |
| migrations | Evolución de la base de datos |
| scripts | Utilidades y pruebas automatizadas |
| docs | Documentación técnica |

## Validación funcional

| Batería | Resultado |
|---|---|
| Regresión general | 16/16 PASS |
| Regresión del backend actualizado | 9/9 PASS |
| HTTP y seguridad final | 195/195 PASS |
| Estados de necesidades | 13/13 PASS |
| Esquemas Pydantic | 45/45 PASS |
| Lint frontend | Sin errores ni advertencias |
| Compilación frontend | PASS |

Los resultados corresponden al entorno de laboratorio
y no representan un porcentaje de cobertura de código.

## Estado del proyecto

Desarrollo funcional finalizado y validado en laboratorio
el 15 de diciembre de 2026.

La reconstrucción de PostgreSQL fue validada mediante
11 migraciones y una prueba de humo HTTP de 11/11 controles.

El despliegue productivo requiere validación adicional.

## Documentaci?n t?cnica

- [Arquitectura del sistema](docs/ARQUITECTURA.md)
- [Base de datos](docs/BASE_DATOS.md)
- [Seguridad](docs/SEGURIDAD.md)
- [Validaci?n y pruebas](docs/PRUEBAS.md)
- [Instalaci?n y despliegue](docs/DESPLIEGUE.md)

## Autor

Daniel Santiago López Villamizar.

Ingeniería de Sistemas - UNIMINUTO.
