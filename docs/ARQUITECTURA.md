# Arquitectura del sistema

## 1. Propósito

Documentar la arquitectura implementada para la plataforma
de visualización y análisis de comunidades afectadas por
desastres naturales.

## 2. Estilo arquitectónico

Monolito modular con separación de responsabilidades
entre presentación, aplicación y persistencia.

## 3. Vista lógica

```mermaid
flowchart TD
    U[Usuario] --> F[React]
    F -->|HTTP JSON JWT| API[FastAPI]
    API --> AUTH[Autenticación]
    API --> ADM[Administración]
    API --> HUM[Gestión humanitaria]
    AUTH --> DB[(PostgreSQL)]
    ADM --> DB
    HUM --> DB
```

## 4. Componentes

| Componente | Responsabilidad |
|---|---|
| React | Presentación e interacción |
| React Router | Navegación |
| AuthProvider | Contexto de autenticación |
| Servicios HTTP | Comunicación con la API |
| FastAPI | Exposición de operaciones REST |
| Pydantic | Validación de entradas |
| Psycopg | Acceso a PostgreSQL |
| PostgreSQL | Persistencia e integridad |

## 5. Vista de despliegue local

```mermaid
flowchart LR
    N[Navegador] --> F[React Vite 5173]
    F --> A[FastAPI Uvicorn 8000]
    A --> P[(PostgreSQL)]
```

| Servicio | Dirección |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://127.0.0.1:8000 |
| Swagger | http://127.0.0.1:8000/docs |
| OpenAPI | http://127.0.0.1:8000/openapi.json |

## 6. Organización del backend

| Módulo | Responsabilidad |
|---|---|
| backend/main.py | Aplicación principal |
| backend/database.py | Conexiones PostgreSQL |
| backend/auth | Autenticación y autorización |
| backend/admin | Administración de desastres |
| backend/humanitaria | Gestión humanitaria |

## 7. Inventario de operaciones REST

| Método | Ruta |
|---|---|
| POST | /auth/login |
| GET | /auth/me |
| GET | /admin/desastres |
| PATCH | /admin/desastres/{id_desastre}/revision |
| GET | /admin/comunidades |
| POST | /admin/comunidades |
| GET | /admin/afectaciones |
| POST | /admin/afectaciones |
| GET | /admin/organizaciones |
| POST | /admin/organizaciones |
| GET | /admin/recursos |
| POST | /admin/recursos |
| GET | /admin/catalogos/categorias-necesidad |
| GET | /admin/necesidades |
| POST | /admin/necesidades |
| GET | /admin/ayudas |
| POST | /admin/ayudas |
| PATCH | /admin/ayudas/{id_ayuda}/estado |
| GET | /admin/asignaciones |
| POST | /admin/asignaciones |
| GET | / |
| GET | /health |
| GET | /catalogos/municipios |
| GET | /catalogos/tipos-desastre |
| GET | /desastres |
| POST | /desastres |
| GET | /desastres/{id_desastre} |
| GET | /estadisticas/resumen |
| GET | /estadisticas/por-tipo |

Total: 29 operaciones REST.

- GET: 18 operaciones.
- POST: 9 operaciones.
- PATCH: 2 operaciones.

## 8. Decisiones arquitectónicas

### ADR-001: Monolito modular

Reducir la complejidad operativa del MVP manteniendo
separación interna por dominios.

### ADR-002: Integridad en PostgreSQL

Proteger las reglas críticas mediante restricciones,
funciones, triggers y bloqueos transaccionales.

### ADR-003: Precisión decimal

Utilizar Decimal, NUMERIC(12,2) y BigInt para evitar
errores de redondeo en cantidades humanitarias.

### ADR-004: Estados dinámicos de necesidades

Calcular los estados mediante la vista
public.v_estados_necesidades.

La cobertura verificada determina si una necesidad
está pendiente, parcial o atendida.

### ADR-005: Aislamiento de pruebas

Ejecutar las pruebas de escritura sobre una base
de laboratorio autorizada y separada.

### ADR-006: Seguridad

Utilizar autenticación JWT y autorización RBAC
para proteger las operaciones administrativas.

## 9. Atributos de calidad

| Atributo | Mecanismo implementado |
|---|---|
| Seguridad | JWT, RBAC y validación |
| Integridad | Restricciones y transacciones |
| Mantenibilidad | Separación modular |
| Consistencia | Bloqueos y validaciones SQL |
| Trazabilidad | Git y pruebas automatizadas |
| Recuperabilidad | Rollback y respaldos |

## 10. Limitaciones

- Arquitectura validada en laboratorio local.
- Despliegue productivo pendiente de validación.
- Sin pruebas exhaustivas de estrés.
- Sin certificación formal de seguridad.
- La columna física necesidades.estado permanece
  por compatibilidad; la API utiliza el estado calculado.

Documento técnico del MVP.
Fecha: 15 de diciembre de 2026.
