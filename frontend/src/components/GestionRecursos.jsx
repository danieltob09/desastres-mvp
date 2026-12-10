import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarRecursos,
  registrarRecurso,
  listarCategoriasNecesidad,
} from '../services/humanitaria.js'

const INICIAL = {
  id_categoria: '',
  nombre: '',
  unidad_medida: '',
  descripcion: '',
  estado: true,
}

export default function GestionRecursos() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)
  const [recursos, setRecursos] = useState([])
  const [categorias, setCategorias] = useState([])
  const [busqueda, setBusqueda] = useState('')
  const [filtroEstado, setFiltroEstado] = useState('todos')
  const [filtroCategoria, setFiltroCategoria] = useState('')
  const [cargando, setCargando] = useState(true)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [version, setVersion] = useState(0)

  const operacion = useRef(false)

  useEffect(() => {
    let cancelado = false

    async function cargar() {
      setCargando(true)
      setError('')

      try {
        const [catalogo, registros] = await Promise.all([
          listarCategoriasNecesidad(authenticatedRequest),
          listarRecursos(authenticatedRequest),
        ])

        if (!cancelado) {
          setCategorias(
            catalogo.filter((c) => c.estado === true)
          )

          setRecursos(registros)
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
    const { name, value, type, checked } = event.target

    setFormulario((anterior) => ({
      ...anterior,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  async function guardar(event) {
    event.preventDefault()

    if (operacion.current || cargando) return

    setError('')
    setMensaje('')

    const idCategoria = Number(formulario.id_categoria)
    const nombre = formulario.nombre.trim()
    const unidad = formulario.unidad_medida.trim()

    if (
      !Number.isInteger(idCategoria) ||
      idCategoria <= 0 ||
      idCategoria > 2147483647 ||
      !categorias.some(
        (c) => Number(c.id_categoria) === idCategoria
      )
    ) {
      setError('Seleccione una categoría activa válida.')
      return
    }

    if (!nombre || nombre.length > 150) {
      setError('Ingrese un nombre válido.')
      return
    }

    if (!unidad || unidad.length > 50) {
      setError('Ingrese una unidad de medida válida.')
      return
    }

    const datos = {
      id_categoria: idCategoria,
      nombre,
      unidad_medida: unidad,
      descripcion: formulario.descripcion.trim() || null,
      estado: formulario.estado,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarRecurso(
        authenticatedRequest,
        datos
      )

      setFormulario(INICIAL)
      setMensaje('Recurso registrado correctamente.')

      try {
        const registros = await listarRecursos(
          authenticatedRequest
        )

        setRecursos(registros)
      } catch {
        setError(
          'El recurso fue guardado, pero no se pudo actualizar el listado. Pulse Actualizar.'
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
      ...recursos.map((r) => [
        String(r.id_categoria),
        r.categoria,
      ]),
    ]).entries()
  ).sort((a, b) =>
    String(a[1]).localeCompare(String(b[1]), 'es')
  )

  const filtro = busqueda.trim().toLowerCase()

  const visibles = recursos.filter((registro) => {
    const coincideEstado =
      filtroEstado === 'todos' ||
      (filtroEstado === 'activos' && registro.estado === true) ||
      (filtroEstado === 'inactivos' && registro.estado === false)

    const coincideCategoria =
      filtroCategoria === '' ||
      String(registro.id_categoria) === filtroCategoria

    const coincideBusqueda = [
      registro.nombre,
      registro.categoria,
      registro.unidad_medida,
      registro.descripcion,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )

    return (
      coincideEstado &&
      coincideCategoria &&
      coincideBusqueda
    )
  })

  const activos = recursos.filter(
    (registro) => registro.estado === true
  ).length

  return (
    <>
      <section className="panel">
        <h2>Registrar recurso</h2>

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

        {!cargando && categorias.length === 0 && (
          <p>No hay categorías activas disponibles.</p>
        )}

        <form onSubmit={guardar}>
          <fieldset
            className="humanitarian-fieldset"
            disabled={cargando || guardando}
          >
            <div className="form-grid">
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

                  {categorias.map((categoria) => (
                    <option
                      key={categoria.id_categoria}
                      value={categoria.id_categoria}
                    >
                      {categoria.nombre}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Nombre *
                <input
                  name="nombre"
                  value={formulario.nombre}
                  onChange={cambiar}
                  maxLength={150}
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

              <label className="humanitarian-checkbox">
                <input
                  type="checkbox"
                  name="estado"
                  checked={formulario.estado}
                  onChange={cambiar}
                />
                Recurso activo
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
              disabled={categorias.length === 0}
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar recurso'}
            </button>
          </fieldset>
        </form>
      </section>

      <section className="panel">
        <h2>Recursos registrados</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar recursos"
            placeholder="Buscar recurso, categoría o unidad"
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
            <option value="todos">Todos</option>
            <option value="activos">Activos</option>
            <option value="inactivos">Inactivos</option>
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
            disabled={cargando || guardando}
            onClick={() => setVersion((valor) => valor + 1)}
          >
            Actualizar
          </button>
        </div>

        <p>
          Total: {recursos.length}
          {' | '}Activos: {activos}
          {' | '}Inactivos: {recursos.length - activos}
          {' | '}Visibles: {visibles.length}
        </p>

        {cargando ? (
          <p role="status">Cargando recursos...</p>
        ) : visibles.length === 0 ? (
          <p>No hay recursos para mostrar.</p>
        ) : (
          <div
            className="table-wrap"
            style={{ overflowX: 'auto' }}
          >
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Recurso</th>
                  <th>Categoría</th>
                  <th>Estado categoría</th>
                  <th>Unidad de medida</th>
                  <th>Descripción</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((registro) => (
                  <tr key={registro.id_recurso}>
                    <td>{registro.id_recurso}</td>
                    <td>{registro.nombre}</td>
                    <td>{registro.categoria}</td>
                    <td>
                      {registro.categoria_activa
                        ? 'Activa'
                        : 'Inactiva'}
                    </td>
                    <td>{registro.unidad_medida}</td>
                    <td>{registro.descripcion ?? '-'}</td>
                    <td>
                      {registro.estado
                        ? 'Activo'
                        : 'Inactivo'}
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
