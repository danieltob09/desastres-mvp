import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarComunidades,
  registrarComunidad,
} from '../services/humanitaria.js'

const INICIAL = {
  id_municipio: '',
  nombre: '',
  descripcion: '',
  direccion: '',
  latitud: '',
  longitud: '',
  poblacion_estimada: '',
  estado: true,
}

export default function GestionComunidades() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)
  const [municipios, setMunicipios] = useState([])
  const [comunidades, setComunidades] = useState([])
  const [busqueda, setBusqueda] = useState('')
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
          authenticatedRequest('/catalogos/municipios'),
          listarComunidades(authenticatedRequest),
        ])

        if (!Array.isArray(catalogo)) {
          throw new Error('Catalogo de municipios invalido.')
        }

        if (!cancelado) {
          setMunicipios(catalogo)
          setComunidades(registros)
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

    const idMunicipio = Number(formulario.id_municipio)
    const poblacion = formulario.poblacion_estimada.trim() === ''
      ? null
      : Number(formulario.poblacion_estimada)
    const nombre = formulario.nombre.trim()

    if (
      !nombre ||
      nombre.length > 150 ||
      !Number.isInteger(idMunicipio) ||
      idMunicipio <= 0 ||
      idMunicipio > 2147483647 ||
      !municipios.some(
        (m) => Number(m.id_municipio) === idMunicipio
      )
    ) {
      setError('Seleccione un municipio y un nombre valido.')
      return
    }

    if (
      poblacion !== null && (
        !Number.isInteger(poblacion) ||
        poblacion < 0 ||
        poblacion > 2147483647
      )
    ) {
      setError('La poblacion estimada no es valida.')
      return
    }

    const latitud = formulario.latitud === ''
      ? null
      : Number(formulario.latitud)

    const longitud = formulario.longitud === ''
      ? null
      : Number(formulario.longitud)

    if (
      (latitud === null) !== (longitud === null) ||
      (
        latitud !== null &&
        (!Number.isFinite(latitud) || Math.abs(latitud) > 90)
      ) ||
      (
        longitud !== null &&
        (!Number.isFinite(longitud) || Math.abs(longitud) > 180)
      )
    ) {
      setError('Ingrese ambas coordenadas validas o deje ambas vacias.')
      return
    }

    const datos = {
      id_municipio: idMunicipio,
      nombre,
      descripcion: formulario.descripcion.trim() || null,
      direccion: formulario.direccion.trim() || null,
      latitud,
      longitud,
      poblacion_estimada: poblacion,
      estado: formulario.estado,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarComunidad(authenticatedRequest, datos)

      setFormulario(INICIAL)
      setMensaje('Comunidad registrada correctamente.')

      try {
        const registros = await listarComunidades(
          authenticatedRequest
        )

        setComunidades(registros)
      } catch {
        setError(
          'La comunidad fue guardada, pero no se pudo actualizar el listado. Pulse Actualizar.'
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

  const visibles = comunidades.filter((comunidad) =>
    [
      comunidad.nombre,
      comunidad.municipio,
      comunidad.departamento,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )
  )

  return (
    <>
      <section className="panel">
        <h2>Registrar comunidad</h2>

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
          <fieldset className="humanitarian-fieldset" disabled={cargando || guardando}>
            <div className="form-grid">
              <label>
                Municipio *
                <select
                  name="id_municipio"
                  value={formulario.id_municipio}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione un municipio
                  </option>

                  {municipios.map((m) => (
                    <option
                      key={m.id_municipio}
                      value={m.id_municipio}
                    >
                      {m.municipio}
                      {m.departamento
                        ? ` - ${m.departamento}`
                        : ''}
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
                Poblacion estimada
                <input
                  type="number"
                  name="poblacion_estimada"
                  min="0"
                  max="2147483647"
                  step="1"
                  value={formulario.poblacion_estimada}
                  onChange={cambiar}
                  placeholder="Sin estimacion"
                />
              </label>

              <label>
                Direccion
                <input
                  name="direccion"
                  maxLength={200}
                  value={formulario.direccion}
                  onChange={cambiar}
                />
              </label>

              <label>
                Latitud
                <input
                  type="number"
                  name="latitud"
                  min="-90"
                  max="90"
                  step="any"
                  value={formulario.latitud}
                  onChange={cambiar}
                />
              </label>

              <label>
                Longitud
                <input
                  type="number"
                  name="longitud"
                  min="-180"
                  max="180"
                  step="any"
                  value={formulario.longitud}
                  onChange={cambiar}
                />
              </label>

              <label>
                Descripcion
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
                Comunidad activa
              </label>
            </div>

            <button
              type="submit"
              className="primary-button"
              disabled={municipios.length === 0}
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar comunidad'}
            </button>
          </fieldset>
        </form>
      </section>

      <section className="panel">
        <h2>Comunidades registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar comunidades"
            placeholder="Buscar comunidad o municipio"
            value={busqueda}
            onChange={(event) =>
              setBusqueda(event.target.value)
            }
          />

          <button
            type="button"
            disabled={cargando || guardando}
            onClick={() => setVersion((valor) => valor + 1)}
          >
            Actualizar
          </button>
        </div>

        <p>Total: {comunidades.length}</p>

        {cargando ? (
          <p role="status">Cargando comunidades...</p>
        ) : visibles.length === 0 ? (
          <p>No hay comunidades para mostrar.</p>
        ) : (
          <div className="table-wrap" style={{ overflowX: 'auto' }}>
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Comunidad</th>
                  <th>Municipio</th>
                  <th>Departamento</th>
                  <th>Poblacion</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((comunidad) => (
                  <tr key={comunidad.id_comunidad}>
                    <td>{comunidad.id_comunidad}</td>
                    <td>{comunidad.nombre}</td>
                    <td>{comunidad.municipio}</td>
                    <td>{comunidad.departamento}</td>
                    <td>{comunidad.poblacion_estimada ?? '-'}</td>
                    <td>
                      {comunidad.estado ? 'Activa' : 'Inactiva'}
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
