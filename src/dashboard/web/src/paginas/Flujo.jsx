import { casos as nCasos, num, pct, se } from '../datos.js'
import Diagrama from '../piezas/Diagrama.jsx'
import Nivel from '../piezas/Nivel.jsx'

function Contenido({ m }) {
  if (m.topico === 'clima') return `${num(m.lluvia, 1)} mm de lluvia`
  if (m.topico === 'casos-reportados') return `${nCasos(m.casos)} de ${m.enfermedad}`
  return <span className="fila">{pct(m.probabilidad)} a {m.horizonte} semanas <Nivel nivel={m.nivel} /></span>
}

export default function Flujo({ estado, provincias }) {
  const r = estado?.replay
  const c = estado?.conteo || {}
  const casos = c['casos-reportados'] || 0
  const clima = c.clima || 0
  const nombres = Object.fromEntries((provincias || []).map((p) => [p.id, p.nombre]))
  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Flujo en vivo</h1>
          <p className="tenue">Cada semana epidemiológica entra por Kafka, Spark calcula el riesgo y la alerta vuelve a Kafka.</p>
        </div>
      </div>
      <div className="cuerpo">
        <section className="tarjeta">
          <header><h2>Recorrido de los datos</h2><span className="tenue chico num">{num(casos)} mensajes de casos, {num(clima)} de clima, {num(c['alertas-riesgo'] || 0)} alertas</span></header>
          <Diagrama estado={estado} />
        </section>
        <section className="tarjeta">
          <header><h2>Avance de la simulación</h2><span className="tenue chico num">{r?.semana ? se(r.semana) : 'Sin iniciar'}, termina en {se(r?.ultima)}</span></header>
          <div className="progreso" role="progressbar" aria-valuemin={0} aria-valuemax={r?.total || 1} aria-valuenow={r?.posicion || 0} aria-label="Semanas publicadas">
            <i style={{ width: `${r?.total ? (100 * r.posicion) / r.total : 0}%` }} />
          </div>
        </section>
        <section className="tarjeta">
          <header><h2>Últimos mensajes</h2></header>
          {estado?.ultimos?.length ? (
            <div className="rueda"><table>
              <thead><tr><th>Hora</th><th>Tópico</th><th>Provincia</th><th>Semana</th><th>Contenido</th></tr></thead>
              <tbody>{estado.ultimos.map((m) => (
                <tr key={m.n}>
                  <td className="num tenue">{new Date(m.hora).toLocaleTimeString('es-EC')}</td><td>{m.topico}</td>
                  <td>{nombres[m.provincia_id] || m.provincia_id}</td><td className="num">SE {m.semana} de {m.anio}</td><td><Contenido m={m} /></td>
                </tr>
              ))}</tbody>
            </table></div>
          ) : <div className="vacio"><p>Inicia la simulación para ver pasar los mensajes.</p></div>}
        </section>
      </div>
    </>
  )
}
