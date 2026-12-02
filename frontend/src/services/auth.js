import { requestJson } from './api.js'

export async function login(correo, contrasena) {
  const data = await requestJson('/auth/login', {
    method: 'POST',
    body: JSON.stringify({
      correo: correo.trim().toLowerCase(),
      contrasena,
    }),
  })

  if (
    typeof data?.access_token !== 'string' ||
    data.token_type !== 'bearer' ||
    !Number.isFinite(data.expires_in) ||
    data.expires_in <= 0
  ) {
    throw new Error('Respuesta de autenticacion inesperada.')
  }

  return data
}

export async function getCurrentUser(token) {
  return requestJson('/auth/me', {
    method: 'GET',
    token,
  })
}
