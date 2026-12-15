import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'

import {
  listarAyudas,
  listarNecesidades,
  listarAsignaciones,
  registrarAsignacion,
} from '../services/humanitaria.js'

const INICIAL = {
  id_ayuda: '',
  id_necesidad: '',
  cantidad_asignada: '',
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

function aCentesimas(valor) {
  const texto = String(valor)

  if (!/^\d{1,10}(\.\d{1,2})?$/.test(texto)) {
    throw new Error('Cantidad decimal incompatible.')
  }

  const [entero, decimal = ''] = texto.split('.')

  return (
    BigInt(entero) * 100n +
    BigInt(decimal.padEnd(2, '0'))
  )
}

function formatearCantidad(valor) {
  const signo = valor < 0n ? '-' : ''
  const absoluto = valor < 0n ? -valor : valor

  const entero = absoluto / 100n

  const decimal = String(
    absoluto % 100n
  ).padStart(2, '0')

  return `${signo}${entero}.${decimal}`
}

function normalizarUnidad(valor) {
  return String(valor ?? '').trim().toLowerCase()
}

function compatibles(ayuda, necesidad) {
  if (!ayuda || !necesidad) return false

  const unidadAyuda = normalizarUnidad(
    ayuda.unidad_medida
  )

  const unidadNecesidad = normalizarUnidad(
    necesidad.unidad_medida
  )

  return (
    Number(ayuda.id_afectacion) ===
      Number(necesidad.id_afectacion) &&
    Number(ayuda.id_categoria) ===
      Number(necesidad.id_categoria) &&
    unidadAyuda !== '' &&
    unidadAyuda === unidadNecesidad
  )
}

function calcularSaldo(
  cantidad,
  asignaciones,
  campo,
  identificador
) {
  const total = asignaciones
    .filter(
      (a) =>
        Number(a[campo]) === Number(identificador)
    )
    .reduce(
      (suma, a) =>
        suma + aCentesimas(a.cantidad_asignada),
      0n
    )

  return aCentesimas(cantidad) - total
}

function existeAsignacion(
  asignaciones,
  idAyuda,
  idNecesidad
) {
  return asignaciones.some(
    (a) =>
      Number(a.id_ayuda) === Number(idAyuda) &&
      Number(a.id_necesidad) === Number(idNecesidad)
  )
}

export default function GestionAsignaciones() {
  const { authenticatedRequest } = useAuth()

  const [formulario, setFormulario] = useState(INICIAL)

  const [ayudas, setAyudas] = useState([])
  const [necesidades, setNecesidades] = useState([])
  const [asignaciones, setAsignaciones] = useState([])

  const [busqueda, setBusqueda] = useState('')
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

      try {
        const [ofertas, demandas, registros] =
          await Promise.all([
            listarAyudas(authenticatedRequest),
            listarNecesidades(authenticatedRequest),
            listarAsignaciones(authenticatedRequest),
          ])

        for (const ayuda of ofertas) {
          aCentesimas(ayuda.cantidad)
        }

        for (const necesidad of demandas) {
          aCentesimas(necesidad.cantidad_requerida)
        }

        for (const asignacion of registros) {
          aCentesimas(asignacion.cantidad_asignada)
        }

        if (!cancelado) {
          setAyudas(ofertas)
          setNecesidades(demandas)
          setAsignaciones(registros)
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

  const ayudaSeleccionada = ayudas.find(
    (a) =>
      String(a.id_ayuda) === formulario.id_ayuda
  )

  const necesidadSeleccionada = necesidades.find(
    (n) =>
      String(n.id_necesidad) === formulario.id_necesidad
  )

  function saldoAyuda(ayuda) {
    return calcularSaldo(
      ayuda.cantidad,
      asignaciones,
      'id_ayuda',
      ayuda.id_ayuda
    )
  }

  function saldoNecesidad(necesidad) {
    return calcularSaldo(
      necesidad.cantidad_requerida,
      asignaciones,
      'id_necesidad',
      necesidad.id_necesidad
    )
  }

  const ayudasDisponibles = ayudas.filter(
    (a) => saldoAyuda(a) > 0n
  )

  const necesidadesCompatibles = necesidades.filter(
    (n) =>
      compatibles(ayudaSeleccionada, n) &&
      saldoNecesidad(n) > 0n &&
      !existeAsignacion(
        asignaciones,
        ayudaSeleccionada.id_ayuda,
        n.id_necesidad
      )
  )

  const disponible = ayudaSeleccionada
    ? saldoAyuda(ayudaSeleccionada)
    : 0n

  const requerido = necesidadSeleccionada
    ? saldoNecesidad(necesidadSeleccionada)
    : 0n

  const maximo =
    disponible < requerido
      ? disponible
      : requerido

  function cambiar(event) {
    const { name, value } = event.target

    setFormulario((anterior) => {
      if (name === 'id_ayuda') {
        return {
          ...INICIAL,
          id_ayuda: value,
        }
      }

      if (name === 'id_necesidad') {
        return {
          ...anterior,
          id_necesidad: value,
          cantidad_asignada: '',
        }
      }

      return {
        ...anterior,
        [name]: value,
      }
    })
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

    const idAyuda = Number(formulario.id_ayuda)
    const idNecesidad = Number(formulario.id_necesidad)

    const cantidad =
      formulario.cantidad_asignada.trim()

    if (
      !identificadorValido(idAyuda) ||
      !ayudaSeleccionada
    ) {
      setError('Seleccione una ayuda valida.')
      return
    }

    if (
      !identificadorValido(idNecesidad) ||
      !necesidadSeleccionada
    ) {
      setError('Seleccione una necesidad valida.')
      return
    }

    if (
      !compatibles(
        ayudaSeleccionada,
        necesidadSeleccionada
      )
    ) {
      setError(
        'La ayuda y la necesidad no son compatibles.'
      )
      return
    }

    if (
      existeAsignacion(
        asignaciones,
        idAyuda,
        idNecesidad
      )
    ) {
      setError('La asignacion ya existe.')
      return
    }

    if (!cantidadValida(cantidad)) {
      setError(
        'Ingrese una cantidad positiva con maximo dos decimales.'
      )
      return
    }

    const cantidadExacta = aCentesimas(cantidad)

    if (cantidadExacta > disponible) {
      setError(
        'La cantidad supera la disponibilidad de la ayuda.'
      )
      return
    }

    if (cantidadExacta > requerido) {
      setError(
        'La cantidad supera el saldo de la necesidad.'
      )
      return
    }

    const datos = {
      id_ayuda: idAyuda,
      id_necesidad: idNecesidad,
      cantidad_asignada: cantidad,
    }

    operacion.current = true
    setGuardando(true)

    try {
      await registrarAsignacion(
        authenticatedRequest,
        datos
      )

      setFormulario(INICIAL)

      setMensaje(
        'Asignacion registrada correctamente.'
      )

      setCargaValida(false)
      setVersion((valor) => valor + 1)

    } catch (err) {
      setError(err.message)

      if (
        err.status === 409 ||
        err.status === 404 ||
        err.status === 422
      ) {
        setCargaValida(false)
        setVersion((valor) => valor + 1)
      }
    } finally {
      operacion.current = false
      setGuardando(false)
    }
  }

  const filtro = busqueda.trim().toLowerCase()

  const visibles = asignaciones.filter((a) => {
    const coincideEstado =
      filtroEstado === '' ||
      a.estado_ayuda === filtroEstado

    const coincideBusqueda = [
      a.id_ayuda_necesidad,
      a.id_ayuda,
      a.id_necesidad,
      a.necesidad,
      a.recurso,
      a.organizacion,
      a.unidad_medida,
    ].some((valor) =>
      String(valor ?? '').toLowerCase().includes(filtro)
    )

    return coincideEstado && coincideBusqueda
  })

  return (
    <>
      <section className="panel">
        <h2>Registrar asignación humanitaria</h2>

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

        {cargaValida && ayudasDisponibles.length === 0 && (
          <p>No hay ayudas con saldo disponible.</p>
        )}

        {cargaValida &&
          ayudaSeleccionada &&
          necesidadesCompatibles.length === 0 && (
            <p>
              No hay necesidades compatibles disponibles
              para esta ayuda.
            </p>
          )}

        <form onSubmit={guardar}>
          <fieldset
            className="humanitarian-fieldset"
            disabled={cargando || guardando || !cargaValida}
          >
            <div className="form-grid">
              <label>
                Ayuda *
                <select
                  name="id_ayuda"
                  value={formulario.id_ayuda}
                  onChange={cambiar}
                  required
                >
                  <option value="">
                    Seleccione una ayuda
                  </option>

                  {ayudasDisponibles.map((a) => (
                    <option
                      key={a.id_ayuda}
                      value={a.id_ayuda}
                    >
                      #{a.id_ayuda} - {a.recurso}
                      {' | '}{a.organizacion}
                      {' | '}{a.estado}
                      {' | Saldo: '}
                      {formatearCantidad(saldoAyuda(a))}
                      {' '}{a.unidad_medida}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Necesidad compatible *
                <select
                  name="id_necesidad"
                  value={formulario.id_necesidad}
                  onChange={cambiar}
                  disabled={!ayudaSeleccionada}
                  required
                >
                  <option value="">
                    Seleccione una necesidad
                  </option>

                  {necesidadesCompatibles.map((n) => (
                    <option
                      key={n.id_necesidad}
                      value={n.id_necesidad}
                    >
                      #{n.id_necesidad} - {n.descripcion}
                      {' | '}{n.prioridad}
                      {' | Saldo: '}
                      {formatearCantidad(saldoNecesidad(n))}
                      {' '}{n.unidad_medida}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Saldo disponible de ayuda
                <input
                  value={
                    ayudaSeleccionada
                      ? formatearCantidad(disponible)
                      : ''
                  }
                  readOnly
                />
              </label>

              <label>
                Saldo requerido de necesidad
                <input
                  value={
                    necesidadSeleccionada
                      ? formatearCantidad(requerido)
                      : ''
                  }
                  readOnly
                />
              </label>

              <label>
                Unidad de medida
                <input
                  value={
                    ayudaSeleccionada?.unidad_medida ?? ''
                  }
                  readOnly
                />
              </label>

              <label>
                Cantidad máxima asignable
                <input
                  value={
                    necesidadSeleccionada
                      ? formatearCantidad(maximo)
                      : ''
                  }
                  readOnly
                />
              </label>

              <label>
                Cantidad asignada *
                <input
                  type="text"
                  inputMode="decimal"
                  name="cantidad_asignada"
                  value={formulario.cantidad_asignada}
                  onChange={cambiar}
                  placeholder="Ej. 150.25"
                  required
                />
              </label>
            </div>

            <div className="list-tools">
              <button
                type="button"
                disabled={
                  !necesidadSeleccionada ||
                  maximo <= 0n
                }
                onClick={() =>
                  setFormulario((anterior) => ({
                    ...anterior,
                    cantidad_asignada:
                      formatearCantidad(maximo),
                  }))
                }
              >
                Utilizar máximo disponible
              </button>

              <button
                type="submit"
                className="primary-button"
                disabled={
                  !ayudaSeleccionada ||
                  !necesidadSeleccionada ||
                  maximo <= 0n
                }
              >
                {guardando
                  ? 'Guardando...'
                  : 'Registrar asignación'}
              </button>
            </div>
          </fieldset>
        </form>

        <p>
          Los saldos son informativos. El servidor
          valida nuevamente la disponibilidad al registrar.
        </p>
      </section>

      <section className="panel">
        <h2>Asignaciones registradas</h2>

        <div className="list-tools">
          <input
            type="search"
            aria-label="Buscar asignaciones"
            placeholder="Buscar necesidad o recurso"
            value={busqueda}
            onChange={(event) =>
              setBusqueda(event.target.value)
            }
          />

          <select
            aria-label="Filtrar por estado de ayuda"
            value={filtroEstado}
            onChange={(event) =>
              setFiltroEstado(event.target.value)
            }
          >
            <option value="">Todos los estados</option>
            <option value="registrada">Registrada</option>
            <option value="entregada">Entregada</option>
            <option value="verificada">Verificada</option>
          </select>

          <button
            type="button"
            disabled={cargando || guardando}
            onClick={() => {
              setError('')
              setVersion((valor) => valor + 1)
            }}
          >
            Actualizar
          </button>
        </div>

        <p>
          Total: {asignaciones.length}
          {' | '}Visibles: {visibles.length}
        </p>

        {cargando ? (
          <p role="status">Cargando asignaciones...</p>
        ) : !cargaValida ? (
          <p>No se pudo cargar la información.</p>
        ) : visibles.length === 0 ? (
          <p>No hay asignaciones para mostrar.</p>
        ) : (
          <div
            className="table-wrap"
            style={{ overflowX: 'auto' }}
          >
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Ayuda</th>
                  <th>Necesidad</th>
                  <th>Afectación</th>
                  <th>Descripción necesidad</th>
                  <th>Organización</th>
                  <th>Recurso</th>
                  <th>Cantidad asignada</th>
                  <th>Unidad</th>
                  <th>Estado ayuda</th>
                </tr>
              </thead>

              <tbody>
                {visibles.map((a) => (
                  <tr key={a.id_ayuda_necesidad}>
                    <td>{a.id_ayuda_necesidad}</td>
                    <td>{a.id_ayuda}</td>
                    <td>{a.id_necesidad}</td>
                    <td>{a.id_afectacion}</td>
                    <td>{a.necesidad}</td>
                    <td>{a.organizacion}</td>
                    <td>{a.recurso}</td>
                    <td>{a.cantidad_asignada}</td>
                    <td>{a.unidad_medida}</td>
                    <td>{a.estado_ayuda}</td>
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
