
import { useCallback, useEffect, useState } from 'react'
import './App.css'
import { requestJson } from './services/api.js'

function App() {
  const [disasters, setDisasters] = useState([])
  const [stats, setStats] = useState(null)
  const [statsByType, setStatsByType] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [revision, setRevision] = useState(0)

  const loadData = useCallback(() => {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller

    async function consultarDatos() {
      try {
        const [
          disasterData,
          statsData,
          statsByTypeData,
        ] = await Promise.all([
          requestJson('/desastres', { signal }),
          requestJson('/estadisticas/resumen', { signal }),
          requestJson('/estadisticas/por-tipo', { signal }),
        ])

        const records = Array.isArray(disasterData)
          ? disasterData
          : disasterData?.value

        if (!Array.isArray(records)) {
          throw new Error(
            'La respuesta del listado no contiene una lista de registros.'
          )
        }

        if (!Array.isArray(statsByTypeData)) {
          throw new Error(
            'La API devolvio estadisticas por tipo con formato inesperado.'
          )
        }

        if (!signal.aborted) {
          setDisasters(records)
          setStats(statsData)
          setStatsByType(statsByTypeData)
        }
      } catch (err) {
        if (!signal.aborted) {
          setError(err.message || 'No fue posible cargar los datos.')
        }
      } finally {
        if (!signal.aborted) {
          setLoading(false)
        }
      }
    }

    consultarDatos()

    return () => controller.abort()
  }, [revision])

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">SISTEMA DE INFORMACION</p>
          <h1>Analisis de desastres</h1>
          <p className="subtitle">
            Consulta y analisis de eventos verificados.
          </p>
        </div>

        <div className={`connection ${loading ? 'is-loading' : error ? 'has-error' : 'is-ready'}`}>
          <span className="status-dot" />
          {loading ? 'Consultando API' : error ? 'Revisar servicio' : 'API disponible'}
        </div>
      </header>
       {stats && (
  <section className="stats-grid" aria-label="Resumen estadístico">
    {[
      ['Total de desastres', stats.total_desastres],
      ['Activos', stats.activos],
      ['Registrados', stats.registrados],
      ['Finalizados', stats.finalizados],
      ['Municipios con eventos', stats.municipios_con_eventos],
    ].map(([label, value]) => (
      <article className="stat-card" key={label}>
        <span>{label}</span>
        <strong>{value}</strong>
      </article>
    ))}
  </section>
)}

<section className="panel">
  <div className="panel-heading">
    <div>
      <p className="section-kicker">ANÁLISIS ESTADÍSTICO</p>
      <h2>Desastres por tipo</h2>
      <p>Distribución de eventos registrados por categoría.</p>
    </div>
  </div>

  {statsByType.length === 0 ? (
    <p className="empty-state">No hay datos para representar.</p>
  ) : (
    <div className="chart-bars">
      {statsByType.map((item) => {
        const maxValue = Math.max(
          1,
          ...statsByType.map((row) => row.cantidad)
        )

        const percentage = (item.cantidad / maxValue) * 100

        return (
          <div className="chart-item" key={item.id_tipo_desastre}>
            <div className="chart-label">
              <span>{item.tipo_desastre}</span>
              <strong>{item.cantidad}</strong>
            </div>

            <div className="chart-track">
              <div
                className="chart-fill"
                style={{ width: `${percentage}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )}
  <p className="chart-note">
    Visualización basada en los registros almacenados en PostgreSQL.
    Los datos actuales son de prueba.
  </p>
</section>

      {error && (
        <div className="alert alert-error" role="alert">
          <strong>No se pudo completar la operacion.</strong>
          <p>{error}</p>
        </div>
      )}





      <section className="panel">
        <div className="panel-heading list-heading">
          <div>
            <p className="section-kicker">CONSULTA</p>
            <h2>Eventos verificados</h2>
            <p>Informacion recuperada desde la API.</p>
          </div>

          <div className="list-tools">
            <span className="count">{disasters.length} registros</span>
            <button type="button" onClick={loadData} disabled={loading}>
              {loading ? 'Actualizando...' : 'Actualizar'}
            </button>
          </div>
        </div>

        {loading && <p className="empty-state">Cargando informacion...</p>}

        {!loading && disasters.length === 0 && (
          <p className="empty-state">No hay eventos verificados.</p>
        )}

        {!loading && disasters.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Evento</th>
                  <th>Tipo</th>
                  <th>Ubicacion</th>
                  <th>Fecha inicio</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {disasters.map((item) => (
                  <tr key={item.id_desastre}>
                    <td>#{item.id_desastre}</td>
                    <td>
                      <strong>{item.nombre}</strong>
                      {item.codigo_externo && (
                        <small className="table-secondary">{item.codigo_externo}</small>
                      )}
                    </td>
                    <td>{item.tipo_desastre || `Tipo ${item.id_tipo_desastre}`}</td>
                    <td>
                      {item.municipio || `Municipio ${item.id_municipio}`}
                      {item.departamento && (
                        <small className="table-secondary">{item.departamento}</small>
                      )}
                    </td>
                    <td>{item.fecha_inicio}</td>
                    <td>
                      <span className={`state state-${item.estado}`}>
                        {item.estado}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <footer className="dashboard-footer">
        Plataforma de visualizacion y analisis de desastres
      </footer>
    </main>
  )
}

export default App
