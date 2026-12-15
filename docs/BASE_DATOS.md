# Base de datos

## 1. Motor de persistencia

PostgreSQL 18.6.

El sistema utiliza un modelo relacional con restricciones,
claves foráneas, índices, funciones, triggers y vistas.

## 2. Inventario de tablas

| Tabla | Responsabilidad |
|---|---|
| roles | Roles de autorización |
| usuarios | Identidad y autenticación |
| departamentos | División territorial |
| municipios | Información municipal |
| tipos_desastre | Clasificación de eventos |
| fuentes_informacion | Fuentes de información |
| desastres | Registro de eventos |
| desastres_fuentes | Relación entre eventos y fuentes |
| comunidades | Comunidades registradas |
| afectaciones | Impacto de los desastres |
| categorias_necesidad | Clasificación humanitaria |
| necesidades | Requerimientos de las comunidades |
| organizaciones | Entidades participantes |
| recursos | Catálogo de recursos |
| ayudas | Recursos aportados |
| ayudas_necesidades | Distribución de ayudas |
| cargas_datos | Registro de cargas de información |

Total: 17 tablas base.

## 3. Modelo relacional humanitario

```mermaid
erDiagram
    DEPARTAMENTOS ||--o{ MUNICIPIOS : contiene
    MUNICIPIOS ||--o{ COMUNIDADES : ubica
    DESASTRES ||--o{ AFECTACIONES : genera
    COMUNIDADES ||--o{ AFECTACIONES : registra
    AFECTACIONES ||--o{ NECESIDADES : identifica
    CATEGORIAS_NECESIDAD ||--o{ NECESIDADES : clasifica
    CATEGORIAS_NECESIDAD ||--o{ RECURSOS : clasifica
    ORGANIZACIONES ||--o{ AYUDAS : aporta
    RECURSOS ||--o{ AYUDAS : identifica
    AFECTACIONES ||--o{ AYUDAS : recibe
    AYUDAS ||--o{ AYUDAS_NECESIDADES : distribuye
    NECESIDADES ||--o{ AYUDAS_NECESIDADES : vincula
```

Vista conceptual del dominio humanitario.

## 4. Migraciones

| Orden | Archivo |
|---|---|
| 1 | 001_seguridad_desastres.sql |
| 2 | 002a_integridad_necesidades.sql |
| 3 | 002b_integridad_recursos.sql |
| 4 | 002c_integridad_asignaciones.sql |
| 5 | 002d1_integridad_actualizaciones.sql |
| 6 | 002d2_integridad_tablas_padre.sql |
| 7 | 002e_integridad_semantica_recursos.sql |
| 8 | 003a_fechas_entrega_ayudas.sql |
| 9 | 003b_estados_ayudas.sql |
| 10 | 003c_sqlstate_estados_ayudas.sql |
| 11 | 004a_estados_necesidades.sql |

El esquema inicial se encuentra en database/schema.sql.

La secuencia completa fue validada sobre una base desechable,
adaptando en memoria el nombre de la base autorizada.
Los archivos SQL originales permanecieron intactos.

Los archivos de migrations/rollback no deben ejecutarse
durante una instalación normal.

## 5. Integridad de asignaciones

Las asignaciones deben cumplir las siguientes reglas:

- Cantidades positivas y finitas.
- Precisión NUMERIC(12,2).
- Compatibilidad entre afectaciones.
- Compatibilidad entre categorías.
- Compatibilidad entre unidades de medida.
- Prohibición de superar la disponibilidad de la ayuda.
- Prohibición de superar la cantidad requerida.
- Prevención de asignaciones duplicadas.
- Protección de la identidad de las asignaciones.

## 6. Control transaccional

Las operaciones críticas utilizan READ COMMITTED
y bloqueos explícitos sobre los registros involucrados.

El trigger de validación de asignaciones mantiene
el siguiente orden de adquisición de bloqueos:

1. Ayuda: FOR UPDATE.
2. Necesidad: FOR UPDATE.
3. Recurso: FOR SHARE.

Este mecanismo protege las cantidades disponibles
frente a escrituras concurrentes.

Las pruebas automatizadas comprobaron conflictos,
sobreasignaciones y rollback transaccional.

## 7. Estados de ayudas

```mermaid
stateDiagram-v2
    [*] --> registrada
    registrada --> entregada
    entregada --> verificada
    verificada --> entregada
    entregada --> registrada
```

| Estado | Significado |
|---|---|
| registrada | Ayuda incorporada al sistema |
| entregada | Entrega efectiva registrada |
| verificada | Entrega confirmada mediante verificación |

La transición a entregada requiere una fecha efectiva
válida y no futura.

La reversión a registrada elimina la fecha efectiva.

Las transiciones conservan las asignaciones existentes.

## 8. Estados de necesidades

La vista public.v_estados_necesidades calcula
dinámicamente la cobertura de cada necesidad.

| Campo | Significado |
|---|---|
| cantidad_requerida | Cantidad solicitada |
| cantidad_asignada | Total comprometido |
| cantidad_verificada | Total asociado a ayudas verificadas |
| saldo_asignacion | Cantidad pendiente de asignar |
| saldo_atencion | Cantidad pendiente de atención verificada |
| estado_calculado | Estado derivado de la cobertura |

### Regla de negocio

| Cobertura verificada | Estado |
|---|---|
| Igual a cero | pendiente |
| Mayor que cero e inferior a la requerida | parcial |
| Igual a la requerida | atendida |

Las ayudas registradas y entregadas consumen
disponibilidad de asignación, pero no representan
atención verificada.

La columna física necesidades.estado permanece
por compatibilidad y no se sincroniza automáticamente.

El listado administrativo de FastAPI utiliza
estado_calculado como fuente de verdad.

## 9. Información territorial

El importador DIVIPOLA utiliza:

- database/imports/divipola.csv
- database/imports/import_divipola.py

La carga validada contiene 33 registros departamentales
y 1103 municipios.

El importador utiliza operaciones UPSERT para actualizar
los registros mediante sus códigos DANE.

## 10. Aislamiento del laboratorio

Las pruebas de escritura se ejecutan sobre una base
autorizada, independiente de la base principal.

Los escenarios temporales utilizan identificadores
generados dinámicamente y limpieza controlada.

## 11. Recuperación

La migración 004a dispone del archivo:

migrations/rollback/004a_estados_necesidades.sql

Antes de eliminar la vista debe revertirse cualquier
versión del backend que dependa de ella.

Los respaldos locales no deben publicarse en Git.

## 12. Limitaciones

- Las migraciones requieren adaptar el destino autorizado.
- Sin pruebas exhaustivas de estrés.
- Sin validación de recuperación integral ante desastres.
- Estado físico de necesidades conservado por compatibilidad.

Documento técnico del MVP.
Fecha: 15 de diciembre de 2026.
