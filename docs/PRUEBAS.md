# Validación y pruebas del sistema

## 1. Objetivo

Verificar el comportamiento funcional, la seguridad,
la integridad de datos y la consistencia transaccional
del MVP mediante pruebas reproducibles.

## 2. Entorno de validación

| Componente | Versión |
|---|---|
| Python | 3.13.5 |
| PostgreSQL | 18.6 |
| FastAPI | 0.156.0 |
| React | 19.3.1 |
| Node.js | 24.14.0 |
| Vite | 8.3.4 |
| Oxlint | 1.89.0 |

Las pruebas se ejecutaron sobre una base de laboratorio
independiente de la base principal.

## 3. Estrategia de pruebas

```mermaid
flowchart TD
    A[Validación de esquemas] --> B[Pruebas de servicios]
    B --> C[Pruebas HTTP]
    C --> D[Seguridad JWT y RBAC]
    D --> E[Integridad transaccional]
    E --> F[Concurrencia]
    F --> G[Regresión consolidada]
    G --> H[Limpieza del laboratorio]
```

## 4. Regresión final

| Batería | Aprobadas | Total |
|---|---:|---:|
| HTTP humanitaria | 6 | 6 |
| HTTP organizaciones y recursos | 11 | 11 |
| HTTP necesidades | 23 | 23 |
| HTTP ayudas | 40 | 40 |
| HTTP estados de ayudas | 26 | 26 |
| HTTP asignaciones | 37 | 37 |
| JWT | 7 | 7 |
| RBAC humanitaria | 10 | 10 |
| Seguridad organizaciones y recursos | 22 | 22 |
| HTTP estados de necesidades | 13 | 13 |
| **Total** | **195** | **195** |

Tasa de aprobación de los casos enumerados: 100%.

La regresión de nueve baterías sobre el backend
actualizado tardó aproximadamente 61.11 segundos.

Las 13 pruebas específicas de estados de necesidades
se ejecutaron en una batería independiente.

## 5. Validaciones complementarias

| Control | Resultado |
|---|---|
| Regresión general | 16/16 baterías PASS |
| Esquemas Pydantic | 45/45 PASS |
| Prototipo SQL de estados | 24/24 PASS |
| Integración del servicio de necesidades | 21/21 PASS |
| Persistencia de asignaciones | 32/32 PASS |
| Servicios JavaScript | 90/90 PASS |
| Validadores JavaScript de necesidades | 50/50 PASS |
| Validadores JavaScript de ayudas | 72/72 PASS |
| Validadores JavaScript de asignaciones | 81/81 PASS |
| Integración administrativa final | 28/28 PASS |
| Lint frontend | 0 errores y 0 advertencias |
| Compilación frontend | PASS |

Estos resultados corresponden a diferentes etapas
del desarrollo y pueden incluir controles repetidos.

No deben sumarse como casos únicos de cobertura.

## 6. Inventario de pruebas HTTP

| Script | Responsabilidad |
|---|---|
| test_http_humanitaria.py | Referencias y acceso |
| test_http_organizaciones_recursos.py | Organizaciones y recursos |
| test_http_necesidades.py | Registro y consulta de necesidades |
| test_http_ayudas.py | Registro, fechas e historial |
| test_http_estados.py | Transiciones de ayudas |
| test_http_asignaciones.py | Compatibilidad y disponibilidad |
| test_http_estados_necesidades.py | Cobertura verificada |

## 7. Pruebas de seguridad

| Script | Responsabilidad |
|---|---|
| test_jwt.py | Validación de tokens |
| test_rbac.py | Autorización por roles |
| test_rbac_humanitaria.py | Acceso administrativo |
| test_seguridad_organizaciones_recursos.py | Permisos y conservación histórica |

Se comprobaron respuestas HTTP 401 y 403,
tokens inválidos y restricciones administrativas.

## 8. Pruebas de concurrencia e integridad

| Script | Responsabilidad |
|---|---|
| test_concurrencia_asignaciones.py | Disponibilidad concurrente |
| test_concurrencia_estados.py | Transiciones concurrentes |
| test_concurrencia_servicio_asignaciones.py | Concurrencia del servicio |
| test_concurrencia_servicio_estados.py | Estados desde el servicio |
| test_concurrencia_integridad.py | Integridad concurrente |
| test_concurrencia_inversa.py | Operaciones inversas |
| test_integridad_semantica.py | Compatibilidad de relaciones |

Las pruebas verificaron bloqueos reales,
conservación de cantidades, rechazo de operaciones
incompatibles y rollback transaccional.

## 9. Estados dinámicos de necesidades

La batería específica utiliza dos ayudas
asignadas a una necesidad de 500 litros.

| Escenario | Cantidad verificada | Estado |
|---|---:|---|
| Ayudas registradas | 0 | pendiente |
| Primera ayuda entregada | 0 | pendiente |
| Primera ayuda verificada | 150 | parcial |
| Ambas ayudas verificadas | 500 | atendida |
| Primera ayuda revertida | 350 | parcial |
| Ambas ayudas revertidas | 0 | pendiente |

También se comprobó que las transacciones
sin confirmar no fueran visibles desde la API.

Los cambios confirmados actualizan la cobertura
y el rollback conserva el estado anterior.

Resultado: 13/13 PASS.

## 10. Ejecución de pruebas

Desde la raíz del repositorio, iniciar el laboratorio:

```powershell
& .\.venv\Scripts\python.exe -m scripts.iniciar_lab
```

En otra terminal, comprobar la conexión:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Ejecutar las baterías seleccionadas:

```powershell
& .\.venv\Scripts\python.exe -m scripts.test_schemas_humanitaria
& .\.venv\Scripts\python.exe -m scripts.test_http_humanitaria
& .\.venv\Scripts\python.exe -m scripts.test_http_estados_necesidades
& .\.venv\Scripts\python.exe -m scripts.test_concurrencia_asignaciones
& .\.venv\Scripts\python.exe -m scripts.test_jwt
```

Algunas pruebas solicitan credenciales administrativas.
Otras generan usuarios temporales automáticamente.

Reiniciar el servidor después de modificar el backend,
ya que el iniciador no activa recarga automática.

## 11. Validación frontend

```powershell
Set-Location frontend
npm run lint
npm run build
```

Última compilación de cierre funcional:

- 49 módulos transformados.
- JavaScript: 334.75 kB.
- JavaScript comprimido: 97.17 kB.
- CSS: 8.52 kB.
- Tiempo observado: 212 ms.
- Cero errores y advertencias de lint.

Los tiempos corresponden al equipo de desarrollo
y no constituyen un benchmark de producción.

## 12. Aislamiento y limpieza

Las pruebas generan escenarios temporales y utilizan
identificadores dinámicos cuando corresponde.

El inventario final confirmó:

| Tabla | Registros residuales |
|---|---:|
| comunidades | 0 |
| afectaciones | 0 |
| organizaciones | 0 |
| recursos | 0 |
| necesidades | 0 |
| ayudas | 0 |
| ayudas_necesidades | 0 |

Se conservaron los seis desastres de laboratorio
y las diez categorías de necesidades.

## 13. Trazabilidad de resultados

| Commit | Responsabilidad |
|---|---|
| 580f8a7 | Independencia de pruebas HTTP |
| 1c8ade2 | Frontend de ayudas y asignaciones |
| a211358 | Estados por cobertura verificada |
| b9f7acc | Frontend de necesidades |
| 5edaa3c | API transaccional de asignaciones |
| ba9c4fe | Estados transaccionales de ayudas |

## 14. Limitaciones

- No se dispone de una medición de cobertura de código.
- No se realizaron pruebas exhaustivas de estrés.
- Quedan escenarios visuales de navegador pendientes.
- La reconstrucción SQL fue validada; no se ejecutó una
  regresión completa sobre la nueva instalación.
- No se ha certificado el despliegue productivo.

Los resultados acreditan el comportamiento de los
escenarios ejecutados en el laboratorio, no la
ausencia absoluta de defectos.

## 15. Conclusión

El MVP superó las baterías funcionales, de seguridad,
integridad y concurrencia ejecutadas durante el cierre.

La regresión final confirmó el comportamiento de
los módulos humanitarios y la actualización dinámica
de necesidades mediante cobertura verificada.

Fecha de cierre funcional: 15 de diciembre de 2026.

## 16. Validación de reconstrucción PostgreSQL

Fecha: 15 de diciembre de 2026.

| Control | Resultado |
|---|---:|
| Tablas base | 17 |
| Migraciones aplicadas | 11/11 |
| Columnas comparadas | 133 |
| Restricciones comparadas | 166 |
| Índices comparados | 47 |
| Triggers comparados | 6 |
| Funciones comparadas | 6 |
| Vistas comparadas | 1 |
| Departamentos importados | 33 |
| Municipios importados | 1103 |
| Municipios sin coordenadas | 0 |
| Diferencias no explicadas | 0 |
| Pruebas de humo HTTP | 11/11 |
| Inventario operativo residual | 0 |

Las diferencias textuales de seis restricciones CHECK
y los saltos CRLF/LF de dos funciones fueron normalizados.

Las migraciones originales conservaron sus hashes.

La prueba de humo utilizó una instancia temporal
de Uvicorn en el puerto 8001, independiente del
laboratorio funcional del puerto 8000.

No se instalaron dependencias adicionales.

La reconstrucción fue validada sobre PostgreSQL 18.6
utilizando una cuenta con privilegios de superusuario.
Esto no acredita una instalación con privilegios mínimos.

La prueba no sustituye una regresión completa ni
una validación de producción.
