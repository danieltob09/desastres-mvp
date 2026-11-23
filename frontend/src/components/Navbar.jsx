import { useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'

export default function Navbar() {
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem('theme') === 'light'
        ? 'light'
        : 'dark'
    } catch {
      return 'dark'
    }
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme

    try {
      localStorage.setItem('theme', theme)
    } catch {
      // La aplicación funciona aunque el almacenamiento no esté disponible.
    }
  }, [theme])

  function toggleTheme() {
    setTheme((previous) =>
      previous === 'dark' ? 'light' : 'dark'
    )
  }

  return (
    <nav className="site-navbar" aria-label="Navegación principal">
      <Link className="site-brand" to="/">
        Plataforma de Desastres
      </Link>

      <div className="site-links">
        <NavLink to="/" end>Inicio</NavLink>
        <NavLink to="/plataforma">Plataforma</NavLink>

        <button
          type="button"
          className="theme-toggle"
          onClick={toggleTheme}
          aria-label={`Cambiar a modo ${theme === 'dark' ? 'claro' : 'oscuro'}`}
          aria-pressed={theme === 'light'}
        >
          {theme === 'dark' ? '☀ Modo claro' : '☾ Modo oscuro'}
        </button>
      </div>
    </nav>
  )
}
