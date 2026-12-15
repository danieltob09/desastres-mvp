async function listar(request, path) {
  const data = await request(path)

  if (!Array.isArray(data)) {
    throw new Error(
      'El listado recibido tiene un formato inesperado.'
    )
  }

  return data
}

async function registrar(request, path, datos) {
  return request(path, {
    method: 'POST',
    body: JSON.stringify(datos),
  })
}

export function listarComunidades(request) {
  return listar(request, '/admin/comunidades')
}

export function registrarComunidad(request, datos) {
  return registrar(request, '/admin/comunidades', datos)
}

export function listarAfectaciones(request) {
  return listar(request, '/admin/afectaciones')
}

export function registrarAfectacion(request, datos) {
  return registrar(request, '/admin/afectaciones', datos)
}

export function listarOrganizaciones(request) {
  return listar(request, '/admin/organizaciones')
}

export function registrarOrganizacion(request, datos) {
  return registrar(request, '/admin/organizaciones', datos)
}

export function listarRecursos(request) {
  return listar(request, '/admin/recursos')
}

export function registrarRecurso(request, datos) {
  return registrar(request, '/admin/recursos', datos)
}

export function listarCategoriasNecesidad(request) {
  return listar(request, '/admin/catalogos/categorias-necesidad')
}

export function listarNecesidades(request) {
  return listar(request, '/admin/necesidades')
}

export function registrarNecesidad(request, datos) {
  return registrar(request, '/admin/necesidades', datos)
}

export function listarAyudas(request) {
  return listar(request, '/admin/ayudas')
}

export function registrarAyuda(request, datos) {
  return registrar(request, '/admin/ayudas', datos)
}

export async function actualizarEstadoAyuda(
  request,
  idAyuda,
  datos
) {
  if (
    !Number.isInteger(idAyuda) ||
    idAyuda <= 0 ||
    idAyuda > 2147483647
  ) {
    throw new Error('Identificador de ayuda invalido.')
  }

  return request(`/admin/ayudas/${idAyuda}/estado`, {
    method: 'PATCH',
    body: JSON.stringify(datos),
  })
}

export function listarAsignaciones(request) {
  return listar(request, '/admin/asignaciones')
}

export function registrarAsignacion(request, datos) {
  return registrar(request, '/admin/asignaciones', datos)
}
