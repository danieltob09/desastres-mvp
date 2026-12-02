export async function listarDesastres(request) {
  const data = await request('/admin/desastres')

  if (!Array.isArray(data)) {
    throw new Error(
      'El listado administrativo tiene un formato inesperado.'
    )
  }

  return data
}

export async function registrarDesastre(request, datos) {
  return request('/desastres', {
    method: 'POST',
    body: JSON.stringify(datos),
  })
}

export async function revisarDesastre(
  request,
  idDesastre,
  estadoVerificacion
) {
  if (!Number.isInteger(idDesastre) || idDesastre <= 0) {
    throw new Error('Identificador de desastre invalido.')
  }

  if (!['verificado', 'rechazado'].includes(estadoVerificacion)) {
    throw new Error('Estado de verificacion invalido.')
  }

  return request(`/admin/desastres/${idDesastre}/revision`, {
    method: 'PATCH',
    body: JSON.stringify({
      estado_verificacion: estadoVerificacion,
    }),
  })
}
