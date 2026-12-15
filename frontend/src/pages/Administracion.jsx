import { useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'
import NavegacionAdmin from '../components/NavegacionAdmin.jsx'
import GestionDesastres from '../components/GestionDesastres.jsx'
import GestionComunidades from '../components/GestionComunidades.jsx'
import GestionAfectaciones from '../components/GestionAfectaciones.jsx'
import GestionOrganizaciones from '../components/GestionOrganizaciones.jsx'
import GestionRecursos from '../components/GestionRecursos.jsx'
import GestionNecesidades from '../components/GestionNecesidades.jsx'
import GestionAyudas from '../components/GestionAyudas.jsx'
import GestionAsignaciones from '../components/GestionAsignaciones.jsx'

export default function Administracion() {
  const { user, logout } = useAuth()

  const [modulo, setModulo] = useState('desastres')

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">
            MODULO ADMINISTRATIVO
          </p>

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

      <NavegacionAdmin
        modulo={modulo}
        onChange={setModulo}
      />

      {modulo === 'desastres' && (
        <GestionDesastres />
      )}

      {modulo === 'comunidades' && (
        <GestionComunidades />
      )}

      {modulo === 'afectaciones' && (
        <GestionAfectaciones />
      )}

      {modulo === 'organizaciones' && (
        <GestionOrganizaciones />
      )}

      {modulo === 'recursos' && (
        <GestionRecursos />
      )}

      {modulo === 'necesidades' && (
        <GestionNecesidades />
      )}

      {modulo === 'ayudas' && (
        <GestionAyudas />
      )}

      {modulo === 'asignaciones' && (
        <GestionAsignaciones />
      )}
    </main>
  )
}
