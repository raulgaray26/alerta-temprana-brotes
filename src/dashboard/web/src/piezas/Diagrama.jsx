import { useEffect, useRef, useState } from 'react'
import { num } from '../datos.js'

// Arquitectura en vivo: cada punto que viaja es un lote real de mensajes que llegó a Kafka.
const W = 128
const H = 64
const Y = 36
const X = [8, 182, 356, 530, 704, 878]
const centro = (i) => X[i] + W / 2
const MEDIO = Y + H / 2
const HDFS = { x: 530, y: 168 }

// Tramos por donde viajan los paquetes: [x1, y1, x2, y2].
const TRAMOS = {
  fuentes: [X[0] + W, MEDIO, X[1], MEDIO],
  productores: [X[1] + W, MEDIO, X[2], MEDIO],
  entrada: [X[2] + W, MEDIO, X[3], MEDIO],
  salida: [X[3] + W, MEDIO, X[4], MEDIO],
  tablero: [X[4] + W, MEDIO, X[5], MEDIO],
  guardar: [centro(3) - 18, Y + H, centro(3) - 18, HDFS.y],
  modelo: [centro(3) + 18, HDFS.y, centro(3) + 18, Y + H],
}
const DURACION = 0.9

function Nodo({ x, y, titulo, detalle, activo, tono }) {
  return (
    <g className={`nodo ${activo ? 'activo' : ''} ${tono || ''}`}>
      <rect x={x} y={y} width={W} height={H} rx={12} />
      <text x={x + W / 2} y={y + 27} className="nodo-titulo">{titulo}</text>
      <text x={x + W / 2} y={y + 46} className="nodo-detalle">{detalle}</text>
    </g>
  )
}

export default function Diagrama({ estado }) {
  const [paquetes, setPaquetes] = useState([])
  const previo = useRef(null)
  const id = useRef(0)
  const relojes = useRef([])
  useEffect(() => () => relojes.current.forEach(clearTimeout), [])
  const c = estado?.conteo || {}
  const r = estado?.replay
  const entrada = (c['casos-reportados'] || 0) + (c.clima || 0)
  const alertas = c['alertas-riesgo'] || 0
  const corriendo = r?.estado === 'corriendo'

  useEffect(() => {
    const antes = previo.current
    previo.current = { entrada, alertas, semana: estado?.emision?.indice }
    if (!antes) return
    const nuevos = []
    const viaje = (tramos, veces) => {
      for (let v = 0; v < veces; v++) {
        tramos.forEach((t, k) => nuevos.push({ id: id.current++, t, retraso: v * 0.22 + k * DURACION }))
      }
    }
    if (entrada > antes.entrada) viaje(['fuentes', 'productores', 'entrada'], Math.min(3, Math.ceil((entrada - antes.entrada) / 40)))
    if (alertas > antes.alertas) {
      const veces = Math.min(3, Math.ceil((alertas - antes.alertas) / 60))
      viaje(['salida', 'tablero'], veces)
      viaje(['guardar'], 1)
    }
    if (estado?.emision?.indice !== antes.semana && estado?.emision) viaje(['modelo'], 1)
    if (!nuevos.length) return
    setPaquetes((p) => [...p, ...nuevos].slice(-80))
    const ultimo = Math.max(...nuevos.map((n) => n.retraso)) + DURACION + 0.2
    const ids = new Set(nuevos.map((n) => n.id))
    relojes.current.push(setTimeout(() => setPaquetes((p) => p.filter((x) => !ids.has(x.id))), ultimo * 1000))
  }, [entrada, alertas, estado?.emision?.indice])

  return (
    <div className="rueda">
      <svg className="diagrama" viewBox="0 0 1014 240" role="img"
        aria-label="Flujo de datos: fuentes, productores, Kafka, Spark Streaming, Kafka de alertas y dashboard; HDFS guarda modelos y alertas.">
        <defs>
          <marker id="flecha" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0 0 8 4 0 8z" className="punta" />
          </marker>
        </defs>
        {Object.entries(TRAMOS).map(([k, [x1, y1, x2, y2]]) => (
          <line key={k} x1={x1} y1={y1} x2={x2 - (x2 > x1 ? 4 : 0)} y2={y2 + (y2 < y1 ? 4 : y2 > y1 ? -4 : 0)} className="tramo" markerEnd="url(#flecha)" />
        ))}
        <polyline points={`${centro(0)},${Y + H} ${centro(0)},${HDFS.y + H / 2} ${HDFS.x - 4},${HDFS.y + H / 2}`} className="tramo lote" markerEnd="url(#flecha)" />
        <text x={centro(0) + 10} y={HDFS.y + H / 2 - 8} className="etiqueta-tramo">Spark batch: limpieza y entrenamiento</text>
        <text x={centro(3) - 24} y={HDFS.y - 26} className="etiqueta-tramo" textAnchor="end">guarda alertas</text>
        <text x={centro(3) + 24} y={HDFS.y - 26} className="etiqueta-tramo">lee el modelo</text>

        <Nodo x={X[0]} y={Y} titulo="Fuentes" detalle="MSP · satélite · clima" activo={corriendo} />
        <Nodo x={X[1]} y={Y} titulo="Productores" detalle={`${num(r?.posicion ?? 0)} de ${num(r?.total ?? 0)} semanas`} activo={corriendo} />
        <Nodo x={X[2]} y={Y} titulo="Kafka" detalle={`${num(entrada)} casos y clima`} activo={corriendo} tono="kafka" />
        <Nodo x={X[3]} y={Y} titulo="Spark Streaming" detalle={estado?.emision ? `emite SE ${estado.emision.semana}` : 'esperando'} activo={corriendo} tono="spark" />
        <Nodo x={X[4]} y={Y} titulo="Kafka" detalle={`${num(alertas)} alertas`} activo={corriendo} tono="kafka" />
        <Nodo x={X[5]} y={Y} titulo="Dashboard" detalle="mapa y ranking" activo={corriendo} />
        <Nodo x={HDFS.x} y={HDFS.y} titulo="HDFS" detalle="/raw · /processed · /models" activo={corriendo} tono="hdfs" />

        {paquetes.map(({ id: k, t, retraso }) => {
          const [x1, y1, x2, y2] = TRAMOS[t]
          return <circle key={k} r={5} className={`paquete ${t}`} style={{ '--x1': `${x1}px`, '--y1': `${y1}px`, '--x2': `${x2}px`, '--y2': `${y2}px`, animationDelay: `${retraso}s`, animationDuration: `${DURACION}s` }} />
        })}
      </svg>
    </div>
  )
}
