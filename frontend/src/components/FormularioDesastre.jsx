import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth.js'
import { requestJson } from '../services/api.js'
import { registrarDesastre } from '../services/admin.js'

const INITIAL_FORM = {
  id_tipo_desastre: '',
  id_municipio: '',
  codigo_externo: '',
  nombre: '',
  descripcion: '',
  fecha_inicio: new Date().toLocaleDateString('sv-SE'),
  fecha_fin: '',
  latitud: '',
  longitud: '',
  estado: 'registrado',
}

export default function FormularioDesastre({ onCreated }) {
  const { authenticatedRequest } = useAuth()

  const [types, setTypes] = useState([])
  const [municipalities, setMunicipalities] = useState([])
  const [form, setForm] = useState(INITIAL_FORM)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function cargarCatalogos() {
      try {
        const [typeData, municipalityData] = await Promise.all([
          requestJson('/catalogos/tipos-desastre', {
            signal: controller.signal,
          }),
          requestJson('/catalogos/municipios', {
            signal: controller.signal,
          }),
        ])

        if (
          !Array.isArray(typeData) ||
          !Array.isArray(municipalityData)
        ) {
          throw new Error('Formato de catalogos inesperado.')
        }

        if (!controller.signal.aborted) {
          setTypes(typeData)
          setMunicipalities(municipalityData)
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message || 'Error al cargar catalogos.')
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    cargarCatalogos()

    return () => controller.abort()
  }, [])

  function handleChange(event) {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setNotice('')

    if (!form.id_tipo_desastre || !form.id_municipio) {
      setError('Selecciona el tipo de desastre y el municipio.')
      return
    }

    if (form.fecha_fin && form.fecha_fin < form.fecha_inicio) {
      setError('La fecha final no puede ser anterior a la fecha inicial.')
      return
    }

    const payload = {
      id_tipo_desastre: Number(form.id_tipo_desastre),
      id_municipio: Number(form.id_municipio),
      codigo_externo: form.codigo_externo.trim() || null,
      nombre: form.nombre.trim(),
      descripcion: form.descripcion.trim() || null,
      fecha_inicio: form.fecha_inicio,
      fecha_fin: form.fecha_fin || null,
      latitud: form.latitud === '' ? null : Number(form.latitud),
      longitud: form.longitud === '' ? null : Number(form.longitud),
      estado: form.estado,
    }

    setSaving(true)

    try {
      const created = await registrarDesastre(authenticatedRequest, payload)

      setNotice(`Registro pendiente de revision. ID: ${created.id_desastre}`)
      setForm({ ...INITIAL_FORM, fecha_inicio: form.fecha_inicio })

      onCreated()
    } catch (err) {
      setError(err.message || 'No fue posible registrar el desastre.')
    } finally {
      setSaving(false)
    }
  }


  return (
    <>
      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="alert alert-success" role="status">
          {notice}
        </div>
      )}

      <section className="panel">
        <div className="panel-heading">
          <div>
            <p className="section-kicker">NUEVO REGISTRO</p>
            <h2>Registrar desastre</h2>
            <p>Completa los datos del evento que deseas documentar.</p>
          </div>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <label>
              Nombre del evento *
              <input
                name="nombre"
                value={form.nombre}
                onChange={handleChange}
                minLength={3}
                maxLength={200}
                placeholder="Ej. Inundacion en zona rural"
                required
              />
            </label>

            <label>
              Tipo de desastre *
              <select
                name="id_tipo_desastre"
                value={form.id_tipo_desastre}
                onChange={handleChange}
                required
              >
                <option value="">Selecciona un tipo</option>
                {types.map((item) => (
                  <option key={item.id_tipo_desastre} value={item.id_tipo_desastre}>
                    {item.nombre}
                  </option>
                ))}
              </select>
            </label>

            <label className="field-wide">
              Municipio *
              <select
                name="id_municipio"
                value={form.id_municipio}
                onChange={handleChange}
                required
              >
                <option value="">Selecciona un municipio</option>
                {municipalities.map((item) => (
                  <option key={item.id_municipio} value={item.id_municipio}>
                    {item.municipio} — {item.departamento}
                  </option>
                ))}
              </select>
              <small>{municipalities.length} municipios disponibles</small>
            </label>

            <label>
              Fecha de inicio *
              <input
                type="date"
                name="fecha_inicio"
                value={form.fecha_inicio}
                onChange={handleChange}
                required
              />
            </label>

            <label>
              Fecha final
              <input
                type="date"
                name="fecha_fin"
                value={form.fecha_fin}
                onChange={handleChange}
                min={form.fecha_inicio || undefined}
              />
            </label>

            <label>
              Codigo externo
              <input
                name="codigo_externo"
                value={form.codigo_externo}
                onChange={handleChange}
                maxLength={100}
                placeholder="Opcional"
              />
            </label>

            <label>
              Estado
              <select name="estado" value={form.estado} onChange={handleChange}>
                <option value="registrado">Registrado</option>
                <option value="activo">Activo</option>
                <option value="finalizado">Finalizado</option>
              </select>
            </label>

            <label>
              Latitud
              <input
                type="number"
                name="latitud"
                value={form.latitud}
                onChange={handleChange}
                min="-90"
                max="90"
                step="any"
                placeholder="Opcional"
              />
            </label>

            <label>
              Longitud
              <input
                type="number"
                name="longitud"
                value={form.longitud}
                onChange={handleChange}
                min="-180"
                max="180"
                step="any"
                placeholder="Opcional"
              />
            </label>

            <label className="field-wide">
              Descripcion
              <textarea
                name="descripcion"
                value={form.descripcion}
                onChange={handleChange}
                rows={3}
                placeholder="Informacion documentada sobre el evento"
              />
            </label>
          </div>

          <div className="form-actions">
            <p className="form-hint">* Campos obligatorios</p>
            <button
              className="primary-button"
              type="submit"
              disabled={loading || saving || types.length === 0 || municipalities.length === 0}
            >
              {saving ? 'Guardando...' : 'Registrar desastre'}
            </button>
          </div>
        </form>
      </section>

    </>
  )
}
