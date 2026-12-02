import { useState } from 'react'

const FILTROS = [
  ['todos', 'Todos'],
  ['pendiente', 'Pendientes'],
  ['verificado', 'Verificados'],
  ['rechazado', 'Rechazados'],
]

export default function TablaDesastresAdmin({
  desastres,
  onRevisar,
  revisando,
}) {
  const [filtro, setFiltro] = useState('todos')

  const registros = filtro === 'todos'
    ? desastres
    : desastres.filter(
        (item) => item.estado_verificacion === filtro
      )

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <p className="section-kicker">
            CONTROL ADMINISTRATIVO
          </p>

          <h2>Gestion de desastres</h2>
          <p>Consulta y revision de eventos almacenados.</p>
        </div>
      </div>

      <div className="list-tools" style={{ flexWrap: 'wrap' }}>
        {FILTROS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={filtro === value}
            className={filtro === value ? 'primary-button' : ''}
            onClick={() => setFiltro(value)}
          >
            {label}
          </button>
        ))}

        <span className="count">
          {registros.length} registros
        </span>
      </div>

      {registros.length === 0 ? (
        <p className="empty-state">
          No hay registros para este filtro.
        </p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Evento</th>
                <th>Tipo</th>
                <th>Municipio</th>
                <th>Estado operativo</th>
                <th>Verificacion</th>
                <th>Revisor</th>
                <th>Fecha de revision</th>
                <th>Acciones</th>
              </tr>
            </thead>

            <tbody>
              {registros.map((item) => (
                <tr key={item.id_desastre}>
                  <td>#{item.id_desastre}</td>
                  <td>{item.nombre}</td>
                  <td>{item.tipo_desastre}</td>
                  <td>{item.municipio}</td>
                  <td>{item.estado}</td>
                  <td>{item.estado_verificacion}</td>
                  <td>{item.verificado_por ?? 'Sin revisar'}</td>
                  <td>
                    {item.fecha_verificacion
                      ? new Date(
                          item.fecha_verificacion
                        ).toLocaleString('es-CO')
                      : 'Sin revisar'}
                  </td>

                  <td>
                    {item.estado_verificacion === 'pendiente' ? (
                      <div style={{
                        display: 'flex',
                        gap: 8,
                        flexWrap: 'wrap',
                      }}>
                        <button
                          type="button"
                          disabled={revisando !== null}
                          onClick={() =>
                            onRevisar(item, 'verificado')
                          }
                          style={{ color: '#16a34a' }}
                        >
                          Aprobar
                        </button>

                        <button
                          type="button"
                          disabled={revisando !== null}
                          onClick={() =>
                            onRevisar(item, 'rechazado')
                          }
                          style={{ color: '#dc2626' }}
                        >
                          Rechazar
                        </button>
                      </div>
                    ) : (
                      <span>Revisado</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
