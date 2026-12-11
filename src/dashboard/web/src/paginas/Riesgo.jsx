import { useMemo, useState } from 'react'
import { ENFERMEDADES, fechas, num, pct, se, useApi } from '../datos.js'
import Control from '../piezas/Control.jsx'
import MapaEcuador from '../piezas/MapaEcuador.jsx'
import Nivel from '../piezas/Nivel.jsx'
import Series from '../piezas/Series.jsx'

const PERIODOS = [[52, '1 año'], [104, '2 años'], [400, 'Todo']]
const FILTROS = [['todos', 'Todas'], ['alto', 'Alto'], ['medio', 'Medio'], ['bajo', 'Bajo'], ['nada', 'Sin dato']]

export default function Riesgo({ estado, provincias }) {
  const [horizonte, setHorizonte] = useState(2)
  const [enfermedad, setEnfermedad] = useState('dengue')
  const [elegida, setElegida] = useState('09')
  const [ventana, setVentana] = useState(104)
  const [filtro, setFiltro] = useState('todos')
  const [geo] = useApi('/api/mapa')
  const clave = `${estado?.conteo?.['alertas-riesgo']}-${estado?.replay?.posicion}`
  const [tablero, error] = useApi(`/api/tablero?enfermedad=${enfermedad}`, clave)
  const [serie] = useApi(`/api/serie?provincia=${elegida}&enfermedad=${enfermedad}&semanas=${ventana}`, clave)

  const alertas = useMemo(
    () => Object.fromEntries((tablero?.alertas || []).filter((a) => a.horizonte === horizonte).map((a) => [a.provincia_id, a])),
    [tablero, horizonte],
  )
  const lista = useMemo(
    () => (provincias || []).map((p) => ({ ...p, alerta: alertas[p.id] })).sort((a, b) => (b.alerta?.probabilidad ?? -1) - (a.alerta?.probabilidad ?? -1) || (b.alerta?.casos ?? 0) - (a.alerta?.casos ?? 0)),
    [provincias, alertas],
  )
  const objetivo = Object.values(alertas)[0]?.objetivo
  const altas = lista.filter((p) => p.alerta?.nivel === 'alto').length
  const nivelDe = (p) => p.alerta?.nivel || 'nada'
  const cuenta = (n) => (n === 'todos' ? lista.length : lista.filter((p) => nivelDe(p) === n).length)
  // El puesto es el del ranking completo, aunque haya filtro.
  const puesto = Object.fromEntries(lista.map((p, i) => [p.id, i + 1]))
  const visibles = filtro === 'todos' ? lista : lista.filter((p) => nivelDe(p) === filtro)
  const nombre = provincias?.find((p) => p.id === elegida)?.nombre
  const corriendo = estado?.replay?.estado === 'corriendo'
  const suya = alertas[elegida]

  return (
    <>
      <div className="cabecera">
        <div>
          <h1>{objetivo ? `${altas} ${altas === 1 ? 'provincia' : 'provincias'} en riesgo alto` : 'Riesgo por provincia'}</h1>
          <p className="tenue">
            {objetivo
              ? `Pronóstico de ${ENFERMEDADES[enfermedad].toLowerCase()} para la ${se(objetivo)} (${fechas(objetivo)}), emitido en la ${se(tablero.emision)}.`
              : 'Probabilidad de brote con 2, 3 y 4 semanas de anticipación.'}
          </p>
        </div>
        <Control replay={estado?.replay} />
      </div>
      <div className="cuerpo">
        <div className="fila">
          <div className="segmentos" role="group" aria-label="Anticipación">
            {[2, 3, 4].map((h) => <button key={h} aria-pressed={h === horizonte} onClick={() => setHorizonte(h)}>{h} semanas</button>)}
          </div>
          {(tablero?.enfermedades?.length || 0) > 1 && (
            <select aria-label="Enfermedad" value={enfermedad} onChange={(e) => setEnfermedad(e.target.value)}>
              {tablero.enfermedades.map((e) => <option key={e} value={e}>{ENFERMEDADES[e]}</option>)}
            </select>
          )}
          {tablero?.emision && (
            <div className="segmentos" role="group" aria-label="Nivel de riesgo">
              {FILTROS.map(([v, n]) => (
                <button key={v} aria-pressed={v === filtro} onClick={() => setFiltro(v)}>{n}<span className="cuenta">{cuenta(v)}</span></button>
              ))}
            </div>
          )}
        </div>
        {error && <div className="tarjeta vacio"><h2>No se pudo leer el tablero</h2><p>{error}</p></div>}
        {!error && tablero && !tablero.emision && (
          <div className="tarjeta vacio">
            <h2>{corriendo ? 'Esperando la primera alerta' : 'Todavía no hay alertas'}</h2>
            <p>{corriendo
              ? 'Las primeras semanas ya están en Kafka. Spark está calculando el riesgo.'
              : 'Inicia la simulación para enviar los datos de 2025 y 2026 por Kafka, semana a semana.'}</p>
          </div>
        )}
        {tablero?.emision && (
          <>
            <div className="dos">
              <section className="tarjeta">
                <header><h2>Mapa de riesgo</h2><span className="tenue chico">{fechas(objetivo)}</span></header>
                <MapaEcuador geo={geo} alertas={alertas} provincias={provincias} elegida={elegida} onElegir={setElegida} filtro={filtro} />
              </section>
              <section className="tarjeta">
                <header><h2>Intervenir primero</h2><span className="tenue chico">Casos de la última semana y probabilidad</span></header>
                <ol className="ranking">
                  {!visibles.length && <li className="sin">Ninguna provincia en este nivel.</li>}
                  {visibles.map(({ id, nombre: n, alerta: a }) => (
                    <li key={id}>
                      <button aria-pressed={id === elegida} onClick={() => setElegida(id)}>
                        <span className="tenue num">{a ? puesto[id] : ''}</span>
                        <span>{n}{a && <span className="tenue chico num"> {num(a.casos)} casos</span>}{a && <span className="pista"><i style={{ width: `${a.probabilidad * 100}%`, background: `var(--${a.nivel})` }} /></span>}</span>
                        <span className="pct num">{a ? pct(a.probabilidad) : ''}</span>
                        <Nivel nivel={a?.nivel} />
                      </button>
                    </li>
                  ))}
                </ol>
              </section>
            </div>
            <section className="tarjeta">
              <header>
                <div>
                  <h2>{nombre}: casos y lluvia</h2>
                  <span className="tenue chico">{suya
                    ? `Última semana: ${num(suya.casos)} casos. En la ${se(objetivo)} sería brote con más de ${num(suya.umbral, 1)}.`
                    : 'El MSP no publica la curva semanal de esta provincia.'}</span>
                </div>
                <div className="segmentos" role="group" aria-label="Periodo">
                  {PERIODOS.map(([v, n]) => <button key={v} aria-pressed={v === ventana} onClick={() => setVentana(v)}>{n}</button>)}
                </div>
              </header>
              {serie && <Series puntos={serie.puntos} actual={serie.actual} />}
            </section>
          </>
        )}
      </div>
      <p className="aviso">Estimación académica con datos preliminares del MSP, CHIRPS y Open-Meteo (ERA5). No reemplaza un diagnóstico ni una declaración oficial.</p>
    </>
  )
}
