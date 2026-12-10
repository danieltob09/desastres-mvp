import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarOrganizaciones,
  registrarOrganizacion,
} from '../services/humanitaria.js'

const TIPOS = [
  ['gubernamental', 'Gubernamental'],
  ['humanitaria', 'Humanitaria'],
  ['privada', 'Privada'],
  ['comunitaria', 'Comunitaria'],
  ['otra', 'Otra'],
]

const INICIAL = {
  nombre: '',
  tipo: '',
  correo: '',
  telefono: '',
  descripcion: '',
  estado: true,
}

export default function GestionOrganizaciones() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)
  const [organizaciones, setOrganizaciones] = useState([])
  const [busqueda, setBusqueda] = useState('')
  const [filtroEstado, setFiltroEstado] = useState('todos')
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
        const registros = await listarOrganizaciones(
          authenticatedRequest
        )

        if (!cancelado) {
          setOrganizaciones(registros)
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

    const nombre = formulario.nombre.trim()
    const correo = formulario.correo.trim()
    const telefono = formulario.telefono.trim()

    if (!nombre || nombre.length > 150) {
      setError('Ingrese un nombre valido.')
      return
    }

    if (!TIPOS.some(([tipo]) => tipo === formulario.tipo)) {
      setError('Seleccione un tipo de organizacion valido.')
      return
    }

    if (correo.length > 150) {
      setError('El correo supera la longitud permitida.')
      return
    }

    if (telefono.length > 20) {
      setError('El telefono supera la longitud permitida.')
      return
    }

    const datos = {
      nombre,
      tipo: formulario.tipo,
      correo: correo || null,
      telefono: telefono || null,
      descripcion: formulario.descripcion.trim() || null,
      estado: formulario.estado,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarOrganizacion(
        authenticatedRequest,
        datos
      )

      setFormulario(INICIAL)
      setMensaje('Organizacion registrada correctamente.')

      try {
        const registros = await listarOrganizaciones(
          authenticatedRequest
        )

        setOrganizaciones(registros)
      } catch {
        setError(
          'La organizacion fue guardada, pero no se pudo actualizar el listado. Pulse Actualizar.'
        )
      }
    } catch (err) {
      setError(err.message)
    } finally {
      operacion.current = false
      setGuardando(false)
    }
  }

  const filtro = busqueda.trim().toLowerCase()

  const visibles = organizaciones.filter((registro) => {
    const coincideEstado =
      filtroEstado === 'todos' ||
      (filtroEstado === 'activas' && registro.estado === true) ||
      (filtroEstado === 'inactivas' && registro.estado === false)

    const coincideBusqueda = [
      registro.nombre,
      registro.tipo,
      registro.correo,
      registro.telefono,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )

    return coincideEstado && coincideBusqueda
  })

  const activas = organizaciones.filter(
    (registro) => registro.estado === true
  ).length

  return (
    <>
      <section className="panel">
        <h2>Registrar organización</h2>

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

        <form onSubmit={guardar}>
          <fieldset
            className="humanitarian-fieldset"
            disabled={cargando || guardando}
          >
            <div className="form-grid">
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
                Tipo de organización *
                <select
                  name="tipo"
                  value={formulario.tipo}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione un tipo
                  </option>

                  {TIPOS.map(([tipo, etiqueta]) => (
                    <option key={tipo} value={tipo}>
                      {etiqueta}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Correo electrónico
                <input
                  type="email"
                  name="correo"
                  value={formulario.correo}
                  onChange={cambiar}
                  maxLength={150}
                />
              </label>

              <label>
                Teléfono
                <input
                  type="tel"
                  name="telefono"
                  value={formulario.telefono}
                  onChange={cambiar}
                  maxLength={20}
                />
              </label>

              <label>
                Descripción
                <textarea
                  name="descripcion"
                  value={formulario.descripcion}
                  onChange={cambiar}
                  rows={3}
                />
              </label>

              <label className="humanitarian-checkbox">
                <input
                  type="checkbox"
                  name="estado"
                  checked={formulario.estado}
                  onChange={cambiar}
                />
                Organización activa
              </label>
            </div>

            <button
              type="submit"
              className="primary-button"
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar organización'}
            </button>
          </fieldset>
        </form>
      </section>

      <section className="panel">
        <h2>Organizaciones registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar organizaciones"
            placeholder="Buscar nombre, tipo o contacto"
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
            <option value="todos">Todas</option>
            <option value="activas">Activas</option>
            <option value="inactivas">Inactivas</option>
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
          Total: {organizaciones.length}
          {' | '}Activas: {activas}
          {' | '}Inactivas: {organizaciones.length - activas}
          {' | '}Visibles: {visibles.length}
        </p>

        {cargando ? (
          <p role="status">Cargando organizaciones...</p>
        ) : visibles.length === 0 ? (
          <p>No hay organizaciones para mostrar.</p>
        ) : (
          <div
            className="table-wrap"
            style={{ overflowX: 'auto' }}
          >
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Nombre</th>
                  <th>Tipo</th>
                  <th>Correo</th>
                  <th>Teléfono</th>
                  <th>Descripción</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((registro) => (
                  <tr key={registro.id_organizacion}>
                    <td>{registro.id_organizacion}</td>
                    <td>{registro.nombre}</td>
                    <td>{registro.tipo}</td>
                    <td>{registro.correo ?? '-'}</td>
                    <td>{registro.telefono ?? '-'}</td>
                    <td>{registro.descripcion ?? '-'}</td>
                    <td>
                      {registro.estado ? 'Activa' : 'Inactiva'}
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
