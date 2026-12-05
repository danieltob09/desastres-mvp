const MODULOS = [
  ['desastres', 'Desastres', true],
  ['comunidades', 'Comunidades', true],
  ['afectaciones', 'Afectaciones', true],
  ['organizaciones', 'Organizaciones', false],
  ['recursos', 'Recursos', false],
  ['necesidades', 'Necesidades', false],
  ['ayudas', 'Ayudas', false],
  ['asignaciones', 'Asignaciones', false],
]

export default function NavegacionAdmin({
  modulo,
  onChange,
}) {
  return (
    <nav
      className="panel"
      aria-label="Modulos administrativos"
    >
      <div className="list-tools" style={{
        justifyContent: 'flex-start',
        gap: 8,
      }}>
        {MODULOS.map(([id, nombre, disponible]) => (
          <button
            key={id}
            type="button"
            disabled={!disponible}
            aria-pressed={modulo === id}
            className={
              modulo === id ? 'primary-button' : ''
            }
            title={
              disponible
                ? nombre
                : 'Modulo pendiente de integracion'
            }
            onClick={() => onChange(id)}
          >
            {nombre}
          </button>
        ))}
      </div>
    </nav>
  )
}
