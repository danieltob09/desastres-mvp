import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth.js'

export default function Login() {
  const { login, isAuthenticated, isAdmin } = useAuth()

  const [correo, setCorreo] = useState('')
  const [contrasena, setContrasena] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  if (isAuthenticated && isAdmin) {
    return <Navigate to="/administracion" replace />
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (loading) return

    setError('')
    setLoading(true)

    try {
      await login(correo, contrasena)
    } catch (err) {
      if (err.status === 401) {
        setError('Correo o contrasena incorrectos.')
      } else if (err.status === 403) {
        setError('No tienes permisos administrativos.')
      } else {
        setError(
          'No fue posible iniciar sesion. Intenta nuevamente.'
        )
      }
    } finally {
      setContrasena('')
      setLoading(false)
    }
  }

  return (
    <main className="dashboard">
      <section
        className="panel"
        style={{ maxWidth: 460, margin: '48px auto' }}
      >
        <div className="panel-heading">
          <div>
            <p className="section-kicker">
              ACCESO RESTRINGIDO
            </p>

            <h1>Acceso administrativo</h1>

            <p>Ingresa tus credenciales para continuar.</p>
          </div>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <label className="field-wide">
              Correo electronico

              <input
                type="email"
                name="correo"
                value={correo}
                onChange={(e) => setCorreo(e.target.value)}
                autoComplete="username"
                maxLength={150}
                disabled={loading}
                required
              />
            </label>

            <label className="field-wide">
              Contrasena

              <input
                type="password"
                name="contrasena"
                value={contrasena}
                onChange={(e) => setContrasena(e.target.value)}
                autoComplete="current-password"
                maxLength={256}
                disabled={loading}
                required
              />
            </label>
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="primary-button"
              disabled={loading}
            >
              {loading ? 'Autenticando...' : 'Iniciar sesion'}
            </button>
          </div>
        </form>

        <p className="form-hint">
          Acceso exclusivo para personal autorizado.
        </p>
      </section>
    </main>
  )
}
