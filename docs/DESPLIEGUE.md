# Instalación, configuración y despliegue

## 1. Propósito

Documentar la preparación del entorno, configuración,
ejecución y recuperación del MVP.

El procedimiento corresponde al entorno de desarrollo
y laboratorio. El despliegue productivo requiere
validación adicional.

## 2. Requisitos tecnológicos

| Componente | Versión validada |
|---|---|
| Python | 3.13.5 |
| PostgreSQL | 18.6 |
| Node.js | 24.14.0 |
| npm | 11.9.0 |
| Sistema operativo | Windows |
| Terminal | PowerShell |

También se requiere Git y acceso autorizado
a una instancia PostgreSQL.

## 3. Arquitectura de despliegue

```mermaid
flowchart TD
    U[Navegador] --> F[React - Puerto 5173]
    F -->|HTTP JSON JWT| A[FastAPI - Puerto 8000]
    A -->|Psycopg| D[(PostgreSQL)]
    E[Variables de entorno] --> A
    M[Migraciones SQL] --> D
```

## 4. Preparación del backend

Desde la raíz del repositorio:

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Las dependencias Python están versionadas
en requirements.txt.

## 5. Variables de entorno

Crear el archivo de configuración local
únicamente si todavía no existe:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Configurar los valores correspondientes
al entorno autorizado.

| Variable | Responsabilidad |
|---|---|
| DB_HOST | Servidor PostgreSQL |
| DB_PORT | Puerto PostgreSQL |
| DB_NAME | Base de datos |
| DB_USER | Usuario de conexión |
| DB_PASSWORD | Contraseña PostgreSQL |
| JWT_SECRET_KEY | Secreto de firma JWT |

No publicar el archivo .env ni compartir
sus valores privados.

## 6. Preparación de PostgreSQL

El esquema inicial se encuentra en:

database/schema.sql

La evolución del esquema está definida
mediante once migraciones principales.

Consultar BASE_DATOS.md para conocer
la secuencia de migraciones.

Antes de aplicar cualquier archivo SQL:

1. Confirmar la identidad de la base de destino.
2. Comprobar los permisos del usuario.
3. Realizar un respaldo si existen datos.
4. Revisar las condiciones de cada migración.
5. Validar la secuencia en una base desechable.
6. Detener el procedimiento ante cualquier error.

No ejecutar automáticamente los archivos
del directorio migrations/rollback.

La reconstrucción fue validada sobre una base desechable.
Las primeras diez migraciones requieren adaptar el nombre
de la base autorizada sin eliminar sus protecciones.

## 7. Importación territorial

Una vez preparado el esquema y confirmada
la identidad de la base de destino:

```powershell
& .\.venv\Scripts\python.exe -m database.imports.import_divipola
```

El importador utiliza el archivo:

database/imports/divipola.csv

La carga territorial validada contiene:

- 33 registros departamentales.
- 1103 municipios.

La importación utiliza operaciones UPSERT
mediante códigos DANE.

## 8. Creación de administrador

El script disponible es:

```powershell
& .\.venv\Scripts\python.exe -m scripts.crear_admin
```

Este script está restringido a la base
de laboratorio autorizada.

Solicita nombres, apellidos, correo
y contraseña de al menos 15 caracteres.

Las contraseñas se almacenan mediante hashing.

No eliminar la protección del laboratorio
para utilizar el script en producción.

El aprovisionamiento de administradores
fuera del laboratorio requiere un procedimiento
específico y autorizado.

## 9. Inicio del laboratorio

Desde la raíz del repositorio:

```powershell
& .\.venv\Scripts\python.exe -m scripts.iniciar_lab
```

El iniciador:

- Carga las variables de entorno.
- Selecciona la base de laboratorio.
- Verifica la identidad de PostgreSQL.
- Valida la configuración JWT.
- Inicia Uvicorn en 127.0.0.1:8000.

No activa recarga automática.

Después de modificar el backend es necesario
reiniciar el proceso para cargar los cambios.

## 10. Inicio del frontend

En otra terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

El archivo package-lock.json permite reproducir
las dependencias del frontend.

La variable opcional VITE_API_URL configura
la dirección del backend.

Dirección predeterminada:

http://127.0.0.1:8000

## 11. Direcciones de acceso

| Servicio | Dirección |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://127.0.0.1:8000 |
| Swagger | http://127.0.0.1:8000/docs |
| OpenAPI | http://127.0.0.1:8000/openapi.json |
| Estado del servicio | http://127.0.0.1:8000/health |

## 12. Verificación de disponibilidad

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Comprobar:

- Estado conectado.
- Identidad de la base autorizada.
- Existencia de las 17 tablas base.

La disponibilidad del endpoint health no sustituye
la validación funcional de las operaciones REST.

## 13. Compilación del frontend

Desde el directorio frontend:

```powershell
npm run lint
npm run build
```

La compilación genera los archivos
estáticos en frontend/dist.

Para una comprobación local de la compilación:

```powershell
npm run preview
```

El servidor de vista previa no constituye
un servidor de producción.

## 14. Diagnóstico operativo

### Puerto 8000 ocupado

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

Identificar el proceso antes de detenerlo.

### Backend desactualizado

Comprobar la fecha de inicio del proceso
y reiniciar el servidor de forma controlada.

### Error de conexión PostgreSQL

Revisar las variables DB_HOST, DB_PORT,
DB_NAME, DB_USER y DB_PASSWORD.

### Error de autenticación

Verificar las credenciales, configuración JWT,
vigencia del token y estado del usuario.

### Error CORS

Comprobar que el origen del frontend
esté autorizado en FastAPI.

### Vista de necesidades inexistente

Verificar la aplicación de la migración:

004a_estados_necesidades.sql

No ejecutar migraciones sin confirmar
la identidad de la base de destino.

## 15. Respaldos y recuperación

PostgreSQL dispone de herramientas como
pg_dump y pg_restore.

Su disponibilidad debe comprobarse
en el entorno de instalación.

Los respaldos deben almacenarse fuera
del repositorio y protegerse contra
accesos no autorizados.

Antes de cualquier restauración:

1. Identificar el respaldo.
2. Confirmar la base de destino.
3. Verificar la compatibilidad de versiones.
4. Realizar una restauración de prueba.
5. Comprobar integridad y disponibilidad.

## 16. Reversión de la migración 004a

Archivo disponible:

migrations/rollback/004a_estados_necesidades.sql

Antes de eliminar la vista debe revertirse
la versión del servicio que depende de ella.

La reversión debe realizarse de manera
controlada, con respaldo y validación posterior.

No forma parte de la instalación normal.

## 17. Requisitos para producción

Antes de publicar un servicio accesible externamente:

- Configurar HTTPS.
- Gestionar secretos de forma segura.
- Aplicar privilegios mínimos en PostgreSQL.
- Configurar los orígenes CORS definitivos.
- Definir el aprovisionamiento de administradores.
- Configurar monitorización y registros.
- Validar respaldos y restauraciones.
- Auditar dependencias.
- Evaluar capacidad y rendimiento.
- Restringir el acceso a endpoints de diagnóstico.
- Validar el aprovisionamiento completo del entorno productivo.

## 18. Estado de validación

El desarrollo funcional fue validado
en el entorno de laboratorio.

La reconstrucción de PostgreSQL y la prueba de humo HTTP
fueron aprobadas utilizando las dependencias existentes.

La restauración integral, instalación de dependencias desde
cero y operación productiva requieren pruebas adicionales.

Consultar PRUEBAS.md y SEGURIDAD.md
para conocer las evidencias y limitaciones.

Documento técnico del MVP.
Fecha: 15 de diciembre de 2026.
