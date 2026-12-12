import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarAfectaciones,
  listarCategoriasNecesidad,
  listarNecesidades,
  registrarNecesidad,
} from '../services/humanitaria.js'

const PRIORIDADES = [
  ['baja', 'Baja'],
  ['media', 'Media'],
  ['alta', 'Alta'],
  ['critica', 'Crítica'],
]

const ESTADOS = [
  ['pendiente', 'Pendiente'],
  ['parcial', 'Parcial'],
  ['atendida', 'Atendida'],
]

const INICIAL = {
  id_afectacion: '',
  id_categoria: '',
  descripcion: '',
  cantidad_requerida: '',
  unidad_medida: '',
  prioridad: 'media',
}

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

export default function GestionNecesidades() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)
  const [afectaciones, setAfectaciones] = useState([])
  const [categorias, setCategorias] = useState([])
  const [necesidades, setNecesidades] = useState([])

  const [busqueda, setBusqueda] = useState('')
  const [filtroPrioridad, setFiltroPrioridad] = useState('')
  const [filtroCategoria, setFiltroCategoria] = useState('')
  const [filtroEstado, setFiltroEstado] = useState('')

  const [cargando, setCargando] = useState(true)
  const [guardando, setGuardando] = useState(false)
  const [cargaValida, setCargaValida] = useState(false)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [version, setVersion] = useState(0)

  const operacion = useRef(false)

  useEffect(() => {
    let cancelado = false

    async function cargar() {
      setCargando(true)
      setCargaValida(false)
      setError('')

      try {
        const [reportes, catalogo, registros] =
          await Promise.all([
            listarAfectaciones(authenticatedRequest),
            listarCategoriasNecesidad(authenticatedRequest),
            listarNecesidades(authenticatedRequest),
          ])

        if (!cancelado) {
          setAfectaciones(reportes)

          setCategorias(
            catalogo.filter((c) => c.estado === true)
          )

          setNecesidades(registros)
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
    const idCategoria = Number(formulario.id_categoria)
    const descripcion = formulario.descripcion.trim()
    const cantidad = formulario.cantidad_requerida.trim()
    const unidad = formulario.unidad_medida.trim()

    if (
      !identificadorValido(idAfectacion) ||
      !afectaciones.some(
        (a) => Number(a.id_afectacion) === idAfectacion
      )
    ) {
      setError('Seleccione una afectación válida.')
      return
    }

    if (
      !identificadorValido(idCategoria) ||
      !categorias.some(
        (c) => Number(c.id_categoria) === idCategoria
      )
    ) {
      setError('Seleccione una categoría activa válida.')
      return
    }

    if (!descripcion) {
      setError('Ingrese una descripción de la necesidad.')
      return
    }

    if (!cantidadValida(cantidad)) {
      setError(
        'Ingrese una cantidad entre 0.01 y 9999999999.99, con máximo dos decimales.'
      )
      return
    }

    if (!unidad || unidad.length > 50) {
      setError('Ingrese una unidad de medida válida.')
      return
    }

    if (
      !PRIORIDADES.some(
        ([valor]) => valor === formulario.prioridad
      )
    ) {
      setError('Seleccione una prioridad válida.')
      return
    }

    const datos = {
      id_afectacion: idAfectacion,
      id_categoria: idCategoria,
      descripcion,
      cantidad_requerida: cantidad,
      unidad_medida: unidad,
      prioridad: formulario.prioridad,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarNecesidad(
        authenticatedRequest,
        datos
      )

      setFormulario(INICIAL)
      setMensaje('Necesidad registrada correctamente.')

      try {
        const registros = await listarNecesidades(
          authenticatedRequest
        )

        setNecesidades(registros)
      } catch {
        setError(
          'La necesidad fue guardada, pero no se pudo actualizar el listado. Pulse Actualizar.'
        )
      }
    } catch (err) {
      setError(err.message)
    } finally {
      operacion.current = false
      setGuardando(false)
    }
  }

  const categoriasFiltro = Array.from(
    new Map([
      ...categorias.map((c) => [
        String(c.id_categoria),
        c.nombre,
      ]),
      ...necesidades.map((n) => [
        String(n.id_categoria),
        n.categoria,
      ]),
    ]).entries()
  ).sort((a, b) =>
    String(a[1]).localeCompare(String(b[1]), 'es')
  )

  const filtro = busqueda.trim().toLowerCase()

  const visibles = necesidades.filter((registro) => {
    const coincidePrioridad =
      filtroPrioridad === '' ||
      registro.prioridad === filtroPrioridad

    const coincideCategoria =
      filtroCategoria === '' ||
      String(registro.id_categoria) === filtroCategoria

    const coincideEstado =
      filtroEstado === '' ||
      registro.estado === filtroEstado

    const coincideBusqueda = [
      registro.id_necesidad,
      registro.descripcion,
      registro.categoria,
      registro.desastre,
      registro.comunidad,
      registro.unidad_medida,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )

    return (
      coincidePrioridad &&
      coincideCategoria &&
      coincideEstado &&
      coincideBusqueda
    )
  })

  const pendientes = necesidades.filter(
    (n) => n.estado === 'pendiente'
  ).length

  const parciales = necesidades.filter(
    (n) => n.estado === 'parcial'
  ).length

  const atendidas = necesidades.filter(
    (n) => n.estado === 'atendida'
  ).length

  return (
    <>
      <section className="panel">
        <h2>Registrar necesidad</h2>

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

        {cargaValida && categorias.length === 0 && (
          <p>No hay categorías activas disponibles.</p>
        )}

        <form onSubmit={guardar}>
          <fieldset
            className="humanitarian-fieldset"
            disabled={cargando || guardando || !cargaValida}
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
                Categoría *
                <select
                  name="id_categoria"
                  value={formulario.id_categoria}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione una categoría
                  </option>

                  {categorias.map((c) => (
                    <option
                      key={c.id_categoria}
                      value={c.id_categoria}
                    >
                      {c.nombre}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Cantidad requerida *
                <input
                  type="text"
                  inputMode="decimal"
                  name="cantidad_requerida"
                  value={formulario.cantidad_requerida}
                  onChange={cambiar}
                  maxLength={13}
                  placeholder="Ej. 150.25"
                  required
                />
              </label>

              <label>
                Unidad de medida *
                <input
                  name="unidad_medida"
                  value={formulario.unidad_medida}
                  onChange={cambiar}
                  maxLength={50}
                  placeholder="Ej. litros, kg, unidades"
                  required
                />
              </label>

              <label>
                Prioridad *
                <select
                  name="prioridad"
                  value={formulario.prioridad}
                  onChange={cambiar}
                  required
                >
                  {PRIORIDADES.map(([valor, etiqueta]) => (
                    <option key={valor} value={valor}>
                      {etiqueta}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field-wide">
                Descripción *
                <textarea
                  name="descripcion"
                  value={formulario.descripcion}
                  onChange={cambiar}
                  rows={3}
                  required
                />
              </label>
            </div>

            <button
              type="submit"
              className="primary-button"
              disabled={
                afectaciones.length === 0 ||
                categorias.length === 0
              }
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar necesidad'}
            </button>
          </fieldset>
        </form>
      </section>

      <section className="panel">
        <h2>Necesidades registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar necesidades"
            placeholder="Buscar necesidad o comunidad"
            value={busqueda}
            onChange={(event) =>
              setBusqueda(event.target.value)
            }
          />

          <select
            aria-label="Filtrar por prioridad"
            value={filtroPrioridad}
            onChange={(event) =>
              setFiltroPrioridad(event.target.value)
            }
          >
            <option value="">Todas las prioridades</option>

            {PRIORIDADES.map(([valor, etiqueta]) => (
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

          <button
            type="button"
            disabled={cargando || guardando}
            onClick={() => setVersion((valor) => valor + 1)}
          >
            Actualizar
          </button>
        </div>

        <p>
          Total: {necesidades.length}
          {' | '}Pendientes: {pendientes}
          {' | '}Parciales: {parciales}
          {' | '}Atendidas: {atendidas}
          {' | '}Visibles: {visibles.length}
        </p>

        {cargando ? (
          <p role="status">Cargando necesidades...</p>
        ) : !cargaValida ? (
          <p>No se pudo cargar la información. Pulse Actualizar.</p>
        ) : visibles.length === 0 ? (
          <p>No hay necesidades para mostrar.</p>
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
                  <th>Categoría</th>
                  <th>Estado categoría</th>
                  <th>Descripción</th>
                  <th>Cantidad requerida</th>
                  <th>Unidad</th>
                  <th>Prioridad</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((registro) => (
                  <tr key={registro.id_necesidad}>
                    <td>{registro.id_necesidad}</td>
                    <td>{registro.id_afectacion}</td>
                    <td>{registro.desastre}</td>
                    <td>{registro.comunidad}</td>
                    <td>{registro.categoria}</td>
                    <td>
                      {registro.categoria_activa
                        ? 'Activa'
                        : 'Inactiva'}
                    </td>
                    <td>{registro.descripcion}</td>
                    <td>{registro.cantidad_requerida}</td>
                    <td>{registro.unidad_medida}</td>
                    <td>{registro.prioridad}</td>
                    <td>{registro.estado}</td>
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
