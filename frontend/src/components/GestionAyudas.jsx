import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarAfectaciones,
  listarOrganizaciones,
  listarRecursos,
  listarAyudas,
  registrarAyuda,
  actualizarEstadoAyuda,
} from '../services/humanitaria.js'

const INICIAL = {
  id_afectacion: '',
  id_organizacion: '',
  id_recurso: '',
  cantidad: '',
  fecha_entrega_prevista: '',
  descripcion: '',
}

const ESTADOS = [
  ['registrada', 'Registrada'],
  ['entregada', 'Entregada'],
  ['verificada', 'Verificada'],
]

function identificadorValido(valor) {
  return (
    Number.isInteger(valor) &&
    valor > 0 &&
    valor <= 2147483647
  )
}

function cantidadValida(valor) {
  return (
    /^\d{1,10}(\.\d{1,2})?$/.test(valor) &&
    /[1-9]/.test(valor)
  )
}

function fechaValida(valor) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(valor)) {
    return false
  }

  if (valor.startsWith('0000-')) {
    return false
  }

  const fecha = new Date(`${valor}T00:00:00Z`)

  return (
    !Number.isNaN(fecha.getTime()) &&
    fecha.toISOString().slice(0, 10) === valor
  )
}


function destinosPermitidos(estado) {
  switch (estado) {
    case 'registrada':
      return ['entregada']
    case 'entregada':
      return ['registrada', 'verificada']
    case 'verificada':
      return ['entregada']
    default:
      return []
  }
}

function fechaLocalActual() {
  const fecha = new Date()

  const anio = String(fecha.getFullYear())
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')

  return `${anio}-${mes}-${dia}`
}

function construirTransicion(actual, destino, fecha, hoy) {
  if (!destinosPermitidos(actual).includes(destino)) {
    throw new Error('Transicion de estado no permitida.')
  }

  if (actual === 'registrada' && destino === 'entregada') {
    if (!fechaValida(fecha)) {
      throw new Error('Ingrese una fecha efectiva valida.')
    }

    if (fecha > hoy) {
      throw new Error('La fecha efectiva no puede ser futura.')
    }

    return {
      estado: destino,
      fecha_entrega_efectiva: fecha,
    }
  }

  return { estado: destino }
}

export default function GestionAyudas() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)

  const [afectaciones, setAfectaciones] = useState([])
  const [organizaciones, setOrganizaciones] = useState([])
  const [recursos, setRecursos] = useState([])
  const [ayudas, setAyudas] = useState([])

  const [busqueda, setBusqueda] = useState('')
  const [filtroEstado, setFiltroEstado] = useState('')
  const [filtroCategoria, setFiltroCategoria] = useState('')

  const [cargando, setCargando] = useState(true)
  const [guardando, setGuardando] = useState(false)
  const [cargaValida, setCargaValida] = useState(false)

  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [version, setVersion] = useState(0)

  const [transicion, setTransicion] = useState(null)
  const [fechaEfectiva, setFechaEfectiva] = useState('')

  const operacion = useRef(false)

  useEffect(() => {
    let cancelado = false

    async function cargar() {
      setCargando(true)
      setCargaValida(false)
      setError('')

      try {
        const [reportes, entidades, catalogo, registros] =
          await Promise.all([
            listarAfectaciones(authenticatedRequest),
            listarOrganizaciones(authenticatedRequest),
            listarRecursos(authenticatedRequest),
            listarAyudas(authenticatedRequest),
          ])

        if (!cancelado) {
          setAfectaciones(reportes)
          setOrganizaciones(entidades)

          setRecursos(
            catalogo.filter((r) => r.estado === true)
          )

          setAyudas(registros)
          setCargaValida(true)
        }
      } catch (err) {
        if (!cancelado) {
          setError(err.message)
        }
      } finally {
        if (!cancelado) {
          setCargando(false)
        }
      }
    }

    cargar()

    return () => {
      cancelado = true
    }
  }, [authenticatedRequest, version])

  const recursoSeleccionado = recursos.find(
    (r) =>
      String(r.id_recurso) === formulario.id_recurso
  )

  function cambiar(event) {
    const { name, value } = event.target

    setFormulario((anterior) => ({
      ...anterior,
      [name]: value,
    }))
  }

  async function guardar(event) {
    event.preventDefault()

    if (
      operacion.current ||
      cargando ||
      !cargaValida
    ) return

    setError('')
    setMensaje('')

    const idAfectacion = Number(formulario.id_afectacion)
    const idOrganizacion = Number(formulario.id_organizacion)
    const idRecurso = Number(formulario.id_recurso)
    const cantidad = formulario.cantidad.trim()

    if (
      !identificadorValido(idAfectacion) ||
      !afectaciones.some(
        (a) => Number(a.id_afectacion) === idAfectacion
      )
    ) {
      setError('Seleccione una afectacion valida.')
      return
    }

    if (
      !identificadorValido(idOrganizacion) ||
      !organizaciones.some(
        (o) => Number(o.id_organizacion) === idOrganizacion
      )
    ) {
      setError('Seleccione una organizacion valida.')
      return
    }

    if (
      !identificadorValido(idRecurso) ||
      !recursoSeleccionado ||
      recursoSeleccionado.estado !== true
    ) {
      setError('Seleccione un recurso activo valido.')
      return
    }

    const idCategoria = Number(
      recursoSeleccionado.id_categoria
    )

    const unidad = String(
      recursoSeleccionado.unidad_medida ?? ''
    ).trim()

    if (
      !identificadorValido(idCategoria) ||
      !unidad ||
      unidad.length > 50
    ) {
      setError('El recurso tiene datos incompatibles.')
      return
    }

    if (!cantidadValida(cantidad)) {
      setError(
        'Ingrese una cantidad entre 0.01 y 9999999999.99, con maximo dos decimales.'
      )
      return
    }

    if (!fechaValida(formulario.fecha_entrega_prevista)) {
      setError('Ingrese una fecha prevista valida.')
      return
    }

    const datos = {
      id_afectacion: idAfectacion,
      id_organizacion: idOrganizacion,
      id_recurso: idRecurso,
      id_categoria_esperada: idCategoria,
      unidad_medida_esperada: unidad,
      cantidad,
      fecha_entrega_prevista:
        formulario.fecha_entrega_prevista,
      descripcion:
        formulario.descripcion.trim() || null,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarAyuda(authenticatedRequest, datos)

      setFormulario(INICIAL)
      setMensaje('Ayuda registrada correctamente.')

      try {
        const registros = await listarAyudas(
          authenticatedRequest
        )

        setAyudas(registros)
      } catch {
        setError(
          'La ayuda fue guardada, pero no se pudo actualizar el listado. Pulse Actualizar.'
        )
      }
    } catch (err) {
      setError(err.message)
    } finally {
      operacion.current = false
      setGuardando(false)
    }
  }


  function iniciarTransicion(ayuda, destino) {
    if (
      operacion.current ||
      cargando ||
      !cargaValida
    ) return

    if (!destinosPermitidos(ayuda.estado).includes(destino)) {
      setError('Transicion de estado no permitida.')
      return
    }

    setError('')
    setMensaje('')

    setTransicion({
      id: ayuda.id_ayuda,
      actual: ayuda.estado,
      destino,
      fechaAnterior: ayuda.fecha_entrega_efectiva,
    })

    setFechaEfectiva('')
  }

  async function confirmarTransicion(event) {
    event.preventDefault()

    if (
      !transicion ||
      operacion.current ||
      cargando ||
      !cargaValida
    ) return

    setError('')
    setMensaje('')

    const ayuda = ayudas.find(
      (a) => a.id_ayuda === transicion.id
    )

    if (!ayuda || ayuda.estado !== transicion.actual) {
      setError('El estado de la ayuda cambio. Actualice el listado.')
      setTransicion(null)
      return
    }

    let datos

    try {
      datos = construirTransicion(
        transicion.actual,
        transicion.destino,
        fechaEfectiva,
        fechaLocalActual()
      )
    } catch (err) {
      setError(err.message)
      return
    }

    operacion.current = true
    setGuardando(true)

    try {
      const resultado = await actualizarEstadoAyuda(
        authenticatedRequest,
        transicion.id,
        datos
      )

      setAyudas((anteriores) =>
        anteriores.map((a) =>
          a.id_ayuda === transicion.id
            ? {
                ...a,
                estado: resultado.estado,
                fecha_entrega_efectiva:
                  resultado.fecha_entrega_efectiva,
              }
            : a
        )
      )

      setTransicion(null)
      setFechaEfectiva('')
      setMensaje('Estado de ayuda actualizado correctamente.')

      try {
        setAyudas(
          await listarAyudas(authenticatedRequest)
        )
      } catch {
        setError(
          'El estado fue actualizado, pero no se pudo recargar el listado. Pulse Actualizar.'
        )
      }
    } catch (err) {
      setError(err.message)

      if (err.status === 409 || err.status === 404) {
        setTransicion(null)
        setFechaEfectiva('')
        setVersion((valor) => valor + 1)
      }
    } finally {
      operacion.current = false
      setGuardando(false)
    }
  }

  const categoriasFiltro = Array.from(
    new Map([
      ...recursos.map((r) => [
        String(r.id_categoria),
        r.categoria,
      ]),
      ...ayudas.map((a) => [
        String(a.id_categoria),
        a.categoria,
      ]),
    ]).entries()
  ).sort((a, b) =>
    String(a[1]).localeCompare(String(b[1]), 'es')
  )

  const filtro = busqueda.trim().toLowerCase()

  const visibles = ayudas.filter((a) => {
    const coincideEstado =
      filtroEstado === '' ||
      a.estado === filtroEstado

    const coincideCategoria =
      filtroCategoria === '' ||
      String(a.id_categoria) === filtroCategoria

    const coincideBusqueda = [
      a.id_ayuda,
      a.organizacion,
      a.recurso,
      a.comunidad,
      a.desastre,
      a.descripcion,
      a.categoria,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )

    return (
      coincideEstado &&
      coincideCategoria &&
      coincideBusqueda
    )
  })

  const registradas = ayudas.filter(
    (a) => a.estado === 'registrada'
  ).length

  const entregadas = ayudas.filter(
    (a) => a.estado === 'entregada'
  ).length

  const verificadas = ayudas.filter(
    (a) => a.estado === 'verificada'
  ).length

  return (
    <>
      <section className="panel">
        <h2>Registrar ayuda humanitaria</h2>

        {error && (
          <p role="alert" className="alert alert-error">
            {error}
          </p>
        )}

        {mensaje && (
          <p role="status" className="alert alert-success">
            {mensaje}
          </p>
        )}

        {cargaValida && afectaciones.length === 0 && (
          <p>Registre primero una afectación.</p>
        )}

        {cargaValida && organizaciones.length === 0 && (
          <p>Registre primero una organización.</p>
        )}

        {cargaValida && recursos.length === 0 && (
          <p>No hay recursos activos disponibles.</p>
        )}

        <form onSubmit={guardar}>
          <fieldset
            className="humanitarian-fieldset"
            disabled={cargando || guardando || !cargaValida || transicion !== null}
          >
            <div className="form-grid">
              <label>
                Afectación *
                <select
                  name="id_afectacion"
                  value={formulario.id_afectacion}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione una afectación
                  </option>

                  {afectaciones.map((a) => (
                    <option
                      key={a.id_afectacion}
                      value={a.id_afectacion}
                    >
                      #{a.id_afectacion} - {a.desastre}
                      {' | '}{a.comunidad}
                      {' | '}{a.fecha_reporte}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Organización *
                <select
                  name="id_organizacion"
                  value={formulario.id_organizacion}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione una organización
                  </option>

                  {organizaciones.map((o) => (
                    <option
                      key={o.id_organizacion}
                      value={o.id_organizacion}
                    >
                      {o.nombre}
                      {o.estado ? '' : ' (Inactiva)'}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Recurso *
                <select
                  name="id_recurso"
                  value={formulario.id_recurso}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione un recurso activo
                  </option>

                  {recursos.map((r) => (
                    <option
                      key={r.id_recurso}
                      value={r.id_recurso}
                    >
                      {r.nombre} | {r.categoria}
                      {' | '}{r.unidad_medida}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Categoría del recurso
                <input
                  value={recursoSeleccionado?.categoria ?? ''}
                  readOnly
                />
              </label>

              <label>
                Unidad de medida
                <input
                  value={
                    recursoSeleccionado?.unidad_medida ?? ''
                  }
                  readOnly
                />
              </label>

              <label>
                Cantidad *
                <input
                  type="text"
                  inputMode="decimal"
                  name="cantidad"
                  value={formulario.cantidad}
                  onChange={cambiar}
                  placeholder="Ej. 200.50"
                  required
                />
              </label>

              <label>
                Fecha de entrega prevista *
                <input
                  type="date"
                  name="fecha_entrega_prevista"
                  value={formulario.fecha_entrega_prevista}
                  onChange={cambiar}
                  required
                />
              </label>

              <label className="field-wide">
                Descripción
                <textarea
                  name="descripcion"
                  value={formulario.descripcion}
                  onChange={cambiar}
                  rows={3}
                />
              </label>
            </div>

            <button
              type="submit"
              className="primary-button"
              disabled={
                afectaciones.length === 0 ||
                organizaciones.length === 0 ||
                recursos.length === 0
              }
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar ayuda'}
            </button>
          </fieldset>
        </form>
      </section>


      {transicion && (
        <section className="panel">
          <h2>Confirmar cambio de estado</h2>

          <p>
            Ayuda #{transicion.id}
            {' | '}{transicion.actual}
            {' -> '}{transicion.destino}
          </p>

          {transicion.destino === 'registrada' && (
            <p>
              Esta reversion eliminara la fecha efectiva.
              Las asignaciones existentes se conservaran.
            </p>
          )}

          {transicion.actual !== 'registrada' &&
            transicion.destino !== 'registrada' && (
              <p>
                Fecha efectiva conservada:
                {' '}{transicion.fechaAnterior}
              </p>
            )}

          <form onSubmit={confirmarTransicion}>
            <fieldset
              className="humanitarian-fieldset"
              disabled={guardando || cargando || !cargaValida}
            >
              {transicion.actual === 'registrada' && (
                <div className="form-grid">
                  <label>
                    Fecha efectiva de entrega *
                    <input
                      type="date"
                      value={fechaEfectiva}
                      max={fechaLocalActual()}
                      onChange={(event) =>
                        setFechaEfectiva(event.target.value)
                      }
                      required
                    />
                  </label>
                </div>
              )}

              <div className="list-tools">
                <button
                  type="submit"
                  className="primary-button"
                >
                  {guardando
                    ? 'Actualizando...'
                    : 'Confirmar cambio'}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setTransicion(null)
                    setFechaEfectiva('')
                  }}
                >
                  Cancelar
                </button>
              </div>
            </fieldset>
          </form>
        </section>
      )}

      <section className="panel">
        <h2>Ayudas registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar ayudas"
            placeholder="Buscar ayuda, recurso u organización"
            value={busqueda}
            onChange={(event) =>
              setBusqueda(event.target.value)
            }
          />

          <select
            aria-label="Filtrar por estado"
            value={filtroEstado}
            onChange={(event) =>
              setFiltroEstado(event.target.value)
            }
          >
            <option value="">Todos los estados</option>

            {ESTADOS.map(([valor, etiqueta]) => (
              <option key={valor} value={valor}>
                {etiqueta}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrar por categoría"
            value={filtroCategoria}
            onChange={(event) =>
              setFiltroCategoria(event.target.value)
            }
          >
            <option value="">Todas las categorías</option>

            {categoriasFiltro.map(([id, nombre]) => (
              <option key={id} value={id}>
                {nombre}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={cargando || guardando || transicion !== null}
            onClick={() => setVersion((valor) => valor + 1)}
          >
            Actualizar
          </button>
        </div>

        <p>
          Total: {ayudas.length}
          {' | '}Registradas: {registradas}
          {' | '}Entregadas: {entregadas}
          {' | '}Verificadas: {verificadas}
          {' | '}Visibles: {visibles.length}
        </p>

        {cargando ? (
          <p role="status">Cargando ayudas...</p>
        ) : !cargaValida ? (
          <p>No se pudo cargar la información.</p>
        ) : visibles.length === 0 ? (
          <p>No hay ayudas para mostrar.</p>
        ) : (
          <div
            className="table-wrap"
            style={{ overflowX: 'auto' }}
          >
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Afectación</th>
                  <th>Desastre</th>
                  <th>Comunidad</th>
                  <th>Organización</th>
                  <th>Recurso</th>
                  <th>Categoría</th>
                  <th>Cantidad</th>
                  <th>Unidad</th>
                  <th>Fecha prevista</th>
                  <th>Fecha efectiva</th>
                  <th>Descripción</th>
                  <th>Estado</th>
                  <th>Acciones</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((a) => (
                  <tr key={a.id_ayuda}>
                    <td>{a.id_ayuda}</td>
                    <td>{a.id_afectacion}</td>
                    <td>{a.desastre}</td>
                    <td>{a.comunidad}</td>
                    <td>
                      {a.organizacion}
                      {a.organizacion_activa
                        ? ''
                        : ' (Inactiva)'}
                    </td>
                    <td>
                      {a.recurso}
                      {a.recurso_activo
                        ? ''
                        : ' (Inactivo)'}
                    </td>
                    <td>
                      {a.categoria}
                      {a.categoria_activa
                        ? ''
                        : ' (Inactiva)'}
                    </td>
                    <td>{a.cantidad}</td>
                    <td>{a.unidad_medida}</td>
                    <td>{a.fecha_entrega_prevista}</td>
                    <td>
                      {a.fecha_entrega_efectiva ?? 'Sin entregar'}
                    </td>
                    <td>{a.descripcion ?? 'Sin descripción'}</td>
                    <td>{a.estado}</td>
                    <td>
                      <div className="list-tools">
                        {destinosPermitidos(a.estado).map(
                          (destino) => (
                            <button
                              key={destino}
                              type="button"
                              disabled={
                                guardando ||
                                cargando ||
                                !cargaValida ||
                                transicion !== null
                              }
                              onClick={() =>
                                iniciarTransicion(a, destino)
                              }
                            >
                              {destino === 'registrada'
                                ? 'Revertir a registrada'
                                : destino === 'verificada'
                                  ? 'Verificar'
                                  : a.estado === 'registrada'
                                    ? 'Registrar entrega'
                                    : 'Revertir a entregada'}
                            </button>
                          )
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
