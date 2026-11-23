import { Link } from 'react-router-dom'

export default function Inicio() {
  return (
    <main className="landing">
      <section className="landing-hero">
        <p className="section-kicker">PROYECTO ACADÉMICO · SEMILLERO</p>

        <h1>Plataforma de visualización y análisis de desastres</h1>

        <p className="landing-description">
          Sistema de información orientado al registro, consulta y
          análisis de eventos de desastre, con el propósito de
          organizar información y facilitar su interpretación.
        </p>

        <Link className="landing-button" to="/plataforma">
          Ingresar a la plataforma
        </Link>
      </section>

      <section className="landing-section">
        <h2>Contexto del proyecto</h2>
        <p>
          Los desastres pueden afectar comunidades, infraestructura
          y recursos. La información relacionada con estos eventos
          puede encontrarse dispersa en distintas fuentes, lo que
          dificulta su consulta y análisis.
        </p>
      </section>

      <section className="landing-section">
        <h2>Problemática identificada</h2>
        <p>
          La dispersión de información y la dificultad para consultar
          registros organizados pueden limitar la comprensión de los
          eventos y sus zonas de afectación.
        </p>
      </section>

      <section className="landing-section">
        <h2>Objetivo de la plataforma</h2>
        <p>
          Desarrollar un sistema que permita registrar, consultar
          y visualizar información sobre desastres mediante una
          interfaz web conectada a una base de datos relacional.
        </p>
      </section>

      <section className="landing-section">
        <h2>Alcance actual</h2>
        <p>
          El prototipo permite registrar eventos, consultar sus
          características y visualizar indicadores estadísticos.
          Los registros utilizados actualmente son datos de prueba.
        </p>
      </section>
    </main>
  )
}
