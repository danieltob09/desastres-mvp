import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'
import { listarDesastres } from '../services/admin.js'

import {
  listarComunidades,
  listarAfectaciones,
  registrarAfectacion,
} from '../services/humanitaria.js'

const CONTADORES = [
  ['personas_afectadas', 'Personas afectadas'],
  ['familias_afectadas', 'Familias afectadas'],
  ['personas_fallecidas', 'Personas fallecidas'],
  ['personas_heridas', 'Personas heridas'],
  ['personas_desaparecidas', 'Personas desaparecidas'],
  ['viviendas_afectadas', 'Viviendas afectadas'],
]

function formularioInicial() {
  return {
    id_desastre: '',
    id_comunidad: '',
    personas_afectadas: '0',
    familias_afectadas: '0',
    personas_fallecidas: '0',
    personas_heridas: '0',
    personas_desaparecidas: '0',
    viviendas_afectadas: '0',
    perdidas_economicas: '',
    descripcion: '',
    fecha_reporte: '',
  }
}

export default function GestionAfectaciones() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(
    formularioInicial
  )

  const [desastres, setDesastres] = useState([])
  const [comunidades, setComunidades] = useState([])
  const [afectaciones, setAfectaciones] = useState([])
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
        const [eventos, poblaciones, registros] =
          await Promise.all([
            listarDesastres(authenticatedRequest),
            listarComunidades(authenticatedRequest),
            listarAfectaciones(authenticatedRequest),
          ])

        if (!cancelado) {
          setDesastres(
            eventos.filter(
              (d) => d.estado_verificacion !== 'rechazado'
            )
          )

          setComunidades(
            poblaciones.filter((c) => c.estado === true)
          )

          setAfectaciones(registros)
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

    if (operacion.current || cargando) return

    setError('')
    setMensaje('')

    const idDesastre = Number(formulario.id_desastre)
    const idComunidad = Number(formulario.id_comunidad)

    if (
      !Number.isInteger(idDesastre) ||
      idDesastre <= 0 ||
      idDesastre > 2147483647 ||
      !desastres.some(
        (d) => Number(d.id_desastre) === idDesastre
      )
    ) {
      setError('Seleccione un desastre valido.')
      return
    }

    if (
      !Number.isInteger(idComunidad) ||
      idComunidad <= 0 ||
      idComunidad > 2147483647 ||
      !comunidades.some(
        (c) => Number(c.id_comunidad) === idComunidad
      )
    ) {
      setError('Seleccione una comunidad activa.')
      return
    }

    if (!formulario.fecha_reporte) {
      setError('Ingrese la fecha del reporte.')
      return
    }

    const datos = {
      id_desastre: idDesastre,
      id_comunidad: idComunidad,
      fecha_reporte: formulario.fecha_reporte,
      descripcion: formulario.descripcion.trim() || null,
      perdidas_economicas: null,
    }

    for (const [campo, etiqueta] of CONTADORES) {
      const valor = Number(formulario[campo])

      if (
        formulario[campo].trim() === '' ||
        !Number.isInteger(valor) ||
        valor < 0 ||
        valor > 2147483647
      ) {
        setError(`${etiqueta}: cantidad invalida.`)
        return
      }

      datos[campo] = valor
    }

    const perdidas = formulario.perdidas_economicas.trim()

    if (perdidas !== '') {
      if (
        !/^\d+(\.\d{1,2})?$/.test(perdidas) ||
        !Number.isFinite(Number(perdidas)) ||
        Number(perdidas) < 0
      ) {
        setError('Las perdidas economicas no son validas.')
        return
      }

      datos.perdidas_economicas = perdidas
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarAfectacion(
        authenticatedRequest,
        datos
      )

      setFormulario(formularioInicial())
      setMensaje('Afectacion registrada correctamente.')

      try {
        const registros = await listarAfectaciones(
          authenticatedRequest
        )

        setAfectaciones(registros)
      } catch {
        setError(
          'La afectacion fue guardada, pero no se pudo actualizar el listado. Pulse Actualizar.'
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

  const visibles = afectaciones.filter((registro) =>
    [
      registro.desastre,
      registro.comunidad,
      registro.fecha_reporte,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )
  )

  return (
    <>
      <section className="panel">
        <h2>Registrar afectacion</h2>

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

        {!cargando && desastres.length === 0 && (
          <p>No hay desastres disponibles.</p>
        )}

        {!cargando && comunidades.length === 0 && (
          <p>Registre primero una comunidad activa.</p>
        )}

        <form onSubmit={guardar}>
          <fieldset className="humanitarian-fieldset" disabled={cargando || guardando}>
            <div className="form-grid">
              <label>
                Desastre *
                <select
                  name="id_desastre"
                  value={formulario.id_desastre}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione un desastre
                  </option>

                  {desastres.map((d) => (
                    <option
                      key={d.id_desastre}
                      value={d.id_desastre}
                    >
                      {d.nombre} - {d.estado_verificacion}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Comunidad *
                <select
                  name="id_comunidad"
                  value={formulario.id_comunidad}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione una comunidad
                  </option>

                  {comunidades.map((c) => (
                    <option
                      key={c.id_comunidad}
                      value={c.id_comunidad}
                    >
                      {c.nombre} - {c.municipio}
                    </option>
                  ))}
                </select>
              </label>

              {CONTADORES.map(([campo, etiqueta]) => (
                <label key={campo}>
                  {etiqueta}
                  <input
                    type="number"
                    name={campo}
                    min="0"
                    max="2147483647"
                    step="1"
                    value={formulario[campo]}
                    onChange={cambiar}
                    required
                  />
                </label>
              ))}

              <label>
                Perdidas economicas
                <input
                  type="number"
                  name="perdidas_economicas"
                  min="0"
                  step="0.01"
                  value={formulario.perdidas_economicas}
                  onChange={cambiar}
                />
              </label>

              <label>
                Fecha de reporte *
                <input
                  type="date"
                  name="fecha_reporte"
                  value={formulario.fecha_reporte}
                  onChange={cambiar}
                  required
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
            </div>

            <button
              type="submit"
              className="primary-button"
              disabled={
                desastres.length === 0 ||
                comunidades.length === 0
              }
            >
              {guardando
                ? 'Guardando...'
                : 'Registrar afectacion'}
            </button>
          </fieldset>
        </form>
      </section>

      <section className="panel">
        <h2>Afectaciones registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar afectaciones"
            placeholder="Buscar desastre o comunidad"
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

        <p>Total: {afectaciones.length}</p>

        {cargando ? (
          <p role="status">Cargando afectaciones...</p>
        ) : visibles.length === 0 ? (
          <p>No hay afectaciones para mostrar.</p>
        ) : (
          <div className="table-wrap" style={{ overflowX: 'auto' }}>
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Desastre</th>
                  <th>Comunidad</th>
                  <th>Personas</th>
                  <th>Familias</th>
                  <th>Fallecidas</th>
                  <th>Heridas</th>
                  <th>Desaparecidas</th>
                  <th>Viviendas</th>
                  <th>Perdidas economicas</th>
                  <th>Fecha</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((registro) => (
                  <tr key={registro.id_afectacion}>
                    <td>{registro.id_afectacion}</td>
                    <td>{registro.desastre}</td>
                    <td>{registro.comunidad}</td>
                    <td>{registro.personas_afectadas}</td>
                    <td>{registro.familias_afectadas}</td>
                    <td>{registro.personas_fallecidas}</td>
                    <td>{registro.personas_heridas}</td>
                    <td>{registro.personas_desaparecidas}</td>
                    <td>{registro.viviendas_afectadas}</td>
                    <td>{registro.perdidas_economicas ?? '-'}</td>
                    <td>{registro.fecha_reporte}</td>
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
