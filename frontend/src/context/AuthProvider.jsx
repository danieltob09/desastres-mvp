import { useCallback, useEffect, useRef, useState } from 'react'
import { AuthContext } from './AuthContext.js'
import {
  login as loginRequest,
  getCurrentUser,
} from '../services/auth.js'
import { requestJson } from '../services/api.js'

export default function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const sessionVersion = useRef(0)

  const logout = useCallback(() => {
    sessionVersion.current += 1
    setSession(null)
  }, [])

  const login = useCallback(async (correo, contrasena) => {
    const version = ++sessionVersion.current
    setSession(null)

    const startedAt = Date.now()
    const data = await loginRequest(correo, contrasena)
    const user = await getCurrentUser(data.access_token)

    if (user?.rol !== 'administrador') {
      throw new Error('Permisos administrativos requeridos.')
    }

    const expiresAt = startedAt + data.expires_in * 1000

    if (expiresAt <= Date.now()) {
      throw new Error('La sesion ha expirado.')
    }

    if (version !== sessionVersion.current) {
      throw new Error('Inicio de sesion cancelado.')
    }

    setSession({
      token: data.access_token,
      user,
      expiresAt,
    })

    return user
  }, [])

  useEffect(() => {
    if (!session) {
      return
    }

    const remaining = Math.max(
      0,
      session.expiresAt - Date.now()
    )

    const timer = window.setTimeout(logout, remaining)

    return () => window.clearTimeout(timer)
  }, [session, logout])

  const authenticatedRequest = useCallback(
    async (path, options = {}) => {
      if (!session || session.expiresAt <= Date.now()) {
        logout()
        throw new Error('Debes iniciar sesion nuevamente.')
      }

      const version = sessionVersion.current

      try {
        return await requestJson(path, {
          ...options,
          token: session.token,
        })
      } catch (error) {
        if (
          (error.status === 401 || error.status === 403) &&
          version === sessionVersion.current
        ) {
          logout()
        }

        throw error
      }
    },
    [session, logout]
  )

  return (
    <AuthContext.Provider
      value={{
        user: session?.user ?? null,
        isAuthenticated: Boolean(session),
        isAdmin: session?.user?.rol === 'administrador',
        login,
        logout,
        authenticatedRequest,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
