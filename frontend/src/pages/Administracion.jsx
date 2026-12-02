import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'
import { listarDesastres, revisarDesastre } from '../services/admin.js'
import TablaDesastresAdmin from '../components/TablaDesastresAdmin.jsx'
import FormularioDesastre from '../components/FormularioDesastre.jsx'

export default function Administracion() {
  const { user, logout, authenticatedRequest } = useAuth()

  const [desastres, setDesastres] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [revisando, setRevisando] = useState(null)
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function cargar() {
      try {
        const data = await listarDesastres(authenticatedRequest)

        if (!cancelled) {
          setDesastres(data)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err.message || 'No fue posible cargar los registros.'
          )
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    cargar()

    return () => {
      cancelled = true
    }
  }, [authenticatedRequest, revision])

  function actualizar() {
    setLoading(true)
    setError('')
    setRevision((previous) => previous + 1)
  }

  async function handleRevisar(item, estado) {
    if (revisando !== null || loading) return

    const accion = estado === 'verificado'
      ? 'aprobar'
      : 'rechazar'

    const confirmado = window.confirm(
      `Deseas ${accion} el evento "${item.nombre}"?`
    )

    if (!confirmado) return

    setRevisando(item.id_desastre)
    setActionError('')
    setNotice('')

    try {
      await revisarDesastre(
        authenticatedRequest,
        item.id_desastre,
        estado
      )

      setNotice(
        `Evento #${item.id_desastre}: ${estado}.`
      )

      actualizar()
    } catch (err) {
      if (err.status === 409) {
        setActionError('El evento ya fue revisado.')
        actualizar()
      } else {
        setActionError(
          err.message || 'No fue posible revisar el evento.'
        )
      }
    } finally {
      setRevisando(null)
    }
  }

  const resumen = [
    ['Total de desastres', desastres.length],
    [
      'Pendientes',
      desastres.filter(
        (d) => d.estado_verificacion === 'pendiente'
      ).length,
    ],
    [
      'Verificados',
      desastres.filter(
        (d) => d.estado_verificacion === 'verificado'
      ).length,
    ],
    [
      'Rechazados',
      desastres.filter(
        (d) => d.estado_verificacion === 'rechazado'
      ).length,
    ],
  ]

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">MODULO ADMINISTRATIVO</p>

          <h1>Panel de administracion</h1>

          <p className="subtitle">
            {user.nombres} {user.apellidos} | {user.rol}
          </p>
        </div>

        <button
          type="button"
          className="primary-button"
          onClick={logout}
        >
          Cerrar sesion
        </button>
      </header>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="alert" role="status">
          {notice}
        </div>
      )}

      {actionError && (
        <div className="alert alert-error" role="alert">
          {actionError}
        </div>
      )}

      <section className="stats-grid">
        {resumen.map(([label, value]) => (
          <article className="stat-card" key={label}>
            <span>{label}</span>
            <strong>{loading || error ? '-' : value}</strong>
          </article>
        ))}
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Control de informacion</h2>

            <p>
              Los datos actuales corresponden al laboratorio.
            </p>
          </div>

          <button
            type="button"
            onClick={actualizar}
            disabled={loading}
          >
            {loading ? 'Consultando...' : 'Actualizar'}
          </button>
        </div>
      </section>

      <FormularioDesastre onCreated={actualizar} />

      {loading && (
        <p className="empty-state">
          Cargando registros administrativos...
        </p>
      )}

      {!loading && !error && (
        <TablaDesastresAdmin
          desastres={desastres}
          onRevisar={handleRevisar}
          revisando={revisando}
        />
      )}
    </main>
  )
}
