import { geoIdentity, geoPath } from 'd3-geo'
import { useMemo, useState } from 'react'
import { casos, fechas, NIVELES, num, pct, se } from '../datos.js'
import Nivel from './Nivel.jsx'

const ANCHO = 640
const ALTO = 590
const GALAPAGOS = '20'

export default function MapaEcuador({ geo, alertas, provincias, elegida, onElegir, filtro = "todos" }) {
  const [encima, setEncima] = useState(null)
  const formas = useMemo(() => {
    if (!geo) return []
    const capa = (f) => ({ type: 'FeatureCollection', features: geo.features.filter(f) })
    // En el ecuador la proyección plana casi no deforma y evita problemas de orientación de polígonos.
    const rutaC = geoPath(geoIdentity().reflectY(true).fitExtent([[40, 8], [ANCHO - 8, ALTO - 8]], capa((f) => f.id !== GALAPAGOS)))
    const rutaI = geoPath(geoIdentity().reflectY(true).fitExtent([[20, 468], [148, 572]], capa((f) => f.id === GALAPAGOS)))
    return geo.features.map((f) => ({ id: f.id, nombre: f.properties.nombre, d: (f.id === GALAPAGOS ? rutaI : rutaC)(f) }))
  }, [geo])
  const poblacion = Object.fromEntries((provincias || []).map((p) => [p.id, p.poblacion]))
  const orden = [...formas].sort((a, b) => (a.id === elegida) - (b.id === elegida))
  const a = encima && alertas[encima.id]

  return (
    <div className="mapa" onPointerLeave={() => setEncima(null)}>
      <svg viewBox={`0 0 ${ANCHO} ${ALTO}`} role="group" aria-label="Mapa de riesgo por provincia">
        <defs>
          <pattern id="rayas" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill="var(--nada)" /><line x1="0" y1="0" x2="0" y2="6" stroke="var(--texto-2)" strokeOpacity="0.28" />
          </pattern>
        </defs>
        <rect x="8" y="448" width="152" height="132" rx="10" fill="none" stroke="var(--borde)" />
        {orden.map((f) => {
          const x = alertas[f.id]
          return (
            <path
              key={f.id} d={f.d} className={`provincia ${f.id === elegida ? 'elegida' : ''} ${filtro !== 'todos' && (x?.nivel || 'nada') !== filtro ? 'apagada' : ''}`}
              style={{ fill: x ? `var(--${x.nivel})` : 'url(#rayas)' }}
              tabIndex={0} role="button" aria-pressed={f.id === elegida}
              aria-label={`${f.nombre}: ${x ? `riesgo ${NIVELES[x.nivel].toLowerCase()}, ${pct(x.probabilidad)}` : 'sin predicción'}`}
              onClick={() => onElegir(f.id)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onElegir(f.id) } }}
              onPointerMove={(e) => {
                const r = e.currentTarget.ownerSVGElement.getBoundingClientRect()
                setEncima({ id: f.id, nombre: f.nombre, x: e.clientX - r.left, y: e.clientY - r.top, ancho: r.width })
              }}
            />
          )
        })}
      </svg>
      {encima && (
        <div className="globo" style={{ left: Math.max(0, Math.min(encima.x + 14, encima.ancho - 210)), top: encima.y + 14 }}>
          {a && <b className="num">{pct(a.probabilidad)}</b>}
          <div style={{ fontWeight: 500 }}>{encima.nombre}</div>
          <Nivel nivel={a?.nivel} />
          {a && <div className="tenue">{se(a.objetivo)} ({fechas(a.objetivo)})<br />Última semana: {casos(a.casos)}<br />Umbral de brote: {num(a.umbral, 1)} casos</div>}
          <div className="tenue">Población: {num(poblacion[encima.id])}</div>
        </div>
      )}
      <div className="leyenda" style={{ marginTop: 12 }}>
        {['alto', 'medio', 'bajo'].map((n) => <span key={n}><i style={{ background: `var(--${n})` }} />{NIVELES[n]}</span>)}
        <span><i style={{ background: 'repeating-linear-gradient(45deg, var(--nada) 0 3px, var(--umbral) 3px 4px)' }} />{NIVELES.nada}</span>
      </div>
    </div>
  )
}
