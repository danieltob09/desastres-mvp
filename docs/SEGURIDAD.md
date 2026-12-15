# Seguridad del sistema

## 1. Objetivo

Proteger la autenticación, autorización, integridad
y acceso a la información de la plataforma.

## 2. Autenticación

El backend utiliza JWT para autenticar solicitudes.

Las contraseñas se protegen mediante hashing Argon2.

La comunicación autenticada utiliza la cabecera:

Authorization: Bearer <token>

```mermaid
sequenceDiagram
    participant U as Usuario
    participant F as React
    participant A as FastAPI
    participant D as PostgreSQL

    U->>F: Credenciales
    F->>A: POST /auth/login
    A->>D: Consultar usuario
    D-->>A: Datos de autenticación
    A->>A: Validar contraseña
    A-->>F: Token JWT
    F->>A: Solicitud autenticada
    A->>A: Validar token y permisos
    A-->>F: Respuesta autorizada
```

## 3. Autorización RBAC

El sistema utiliza control de acceso basado en roles.

| Rol | Acceso administrativo humanitario |
|---|---|
| administrador | Permitido |
| investigador | Denegado |
| usuario | Denegado |
| Anónimo | Denegado |

La autorización se verifica en el backend.

La protección de rutas en React complementa
la experiencia de usuario, pero no sustituye
los controles de seguridad de FastAPI.

## 4. Validación JWT

Las pruebas automatizadas verifican:

- Token válido.
- Token manipulado.
- Token expirado.
- Firma incorrecta.
- Audiencia incorrecta.
- Emisor incorrecto.
- Expiración ausente.

Resultado: 7/7 PASS.

## 5. Validación de entradas

Pydantic valida los datos recibidos por la API.

Los controles incluyen:

- Identificadores válidos.
- Campos obligatorios.
- Longitudes permitidas.
- Cantidades positivas y finitas.
- Precisión decimal.
- Estados y prioridades permitidos.
- Fechas válidas.
- Referencias existentes.

Resultado de esquemas humanitarios: 45/45 PASS.

## 6. Integridad de la información

PostgreSQL incorpora mecanismos complementarios:

- Claves primarias y foráneas.
- Restricciones CHECK.
- Restricciones de unicidad.
- Consultas parametrizadas.
- Funciones y triggers.
- Bloqueos transaccionales.
- Prevención de sobreasignaciones.
- Validación de transiciones de estado.
- Rollback ante operaciones fallidas.

Las reglas críticas no dependen exclusivamente
de las validaciones del frontend.

## 7. Respuestas HTTP

| Código | Interpretación |
|---|---|
| 200 | Operación exitosa |
| 201 | Registro creado |
| 401 | Autenticación inválida o ausente |
| 403 | Permisos insuficientes |
| 404 | Recurso no encontrado |
| 409 | Conflicto funcional o transaccional |
| 422 | Datos o referencias inválidas |
| 500 | Error interno |
| 503 | Servicio de datos no disponible |

## 8. Configuración CORS

Orígenes autorizados en desarrollo:

- http://localhost:5173
- http://127.0.0.1:5173

Métodos permitidos:

- GET
- POST
- PATCH

Cabeceras permitidas:

- Content-Type
- Authorization

La configuración actual está orientada al entorno local.

## 9. Gestión de secretos

Las variables privadas se almacenan fuera
del código fuente mediante archivos de entorno.

| Variable | Responsabilidad |
|---|---|
| DB_HOST | Servidor PostgreSQL |
| DB_PORT | Puerto PostgreSQL |
| DB_NAME | Base de datos |
| DB_USER | Usuario de conexión |
| DB_PASSWORD | Contraseña de conexión |
| JWT_SECRET_KEY | Secreto de firma JWT |

El archivo .env.example constituye una plantilla.

No deben publicarse credenciales reales, tokens,
claves privadas ni respaldos con información sensible.

## 10. Protección del repositorio

El archivo .gitignore excluye:

- Archivos de entorno privados.
- Entornos virtuales.
- Dependencias de Node.js.
- Compilaciones del frontend.
- Respaldos locales.
- Archivos de diagnóstico y registros temporales.

La inspección inicial no identificó archivos .env,
.backup, .dump, .pem o .key versionados.

La auditoría preliminar inspeccionó 15 commits y 121
versiones de archivos, incluyendo 60 versiones Python.

El único hallazgo AST correspondió al tipo de token bearer.
No se identificaron secretos reales mediante los controles
aplicados. El análisis no garantiza su ausencia absoluta.

## 11. Aislamiento del laboratorio

Las pruebas de escritura se realizan sobre una base
de laboratorio autorizada.

Los scripts comprueban la identidad de la base
antes de ejecutar operaciones de prueba.

Los escenarios temporales se eliminan mediante
procedimientos de limpieza controlada.

El script de creación de administradores está
restringido al laboratorio y exige contraseñas
de al menos 15 caracteres.

## 12. Evidencias de seguridad

| Batería | Resultado |
|---|---|
| JWT | 7/7 PASS |
| RBAC humanitaria | 10/10 PASS |
| Seguridad de organizaciones y recursos | 22/22 PASS |

Total de estas tres baterías: 39/39 PASS.

Las pruebas HTTP de los demás módulos también
incluyen controles de autenticación y autorización.

## 13. Requisitos previos a producción

Antes de realizar un despliegue externo:

- Configurar HTTPS.
- Aplicar privilegios mínimos en PostgreSQL.
- Revisar la configuración CORS.
- Gestionar y rotar secretos.
- Auditar vulnerabilidades de dependencias.
- Evaluar límites de solicitudes.
- Revisar registros y monitorización.
- Validar restauración de respaldos.
- Definir procedimientos de respuesta a incidentes.

## 14. Limitaciones

Las pruebas realizadas corresponden al laboratorio.

No constituyen una certificación formal de seguridad,
una auditoría de penetración ni una garantía de
ausencia de vulnerabilidades.

El despliegue productivo requiere validación adicional.

Documento técnico del MVP.
Fecha: 15 de diciembre de 2026.
