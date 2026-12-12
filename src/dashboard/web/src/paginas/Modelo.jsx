import { useState } from 'react'
import { ENFERMEDADES, num, pct, useApi } from '../datos.js'

const ALGORITMOS = { rf: 'Random Forest', gbt: 'GBT' }
const VARIABLES = {
  lluvia_lag_1: 'Lluvia, hace 1 semana', lluvia_lag_2: 'Lluvia, hace 2 semanas', lluvia_lag_3: 'Lluvia, hace 3 semanas', lluvia_lag_4: 'Lluvia, hace 4 semanas',
  agua_pct: 'Agua estancada', temperatura_c: 'Temperatura', humedad_pct: 'Humedad', casos_lag_1: 'Casos, hace 1 semana', casos_lag_2: 'Casos, hace 2 semanas',
  casos_lag_3: 'Casos, hace 3 semanas', casos_lag_4: 'Casos, hace 4 semanas', densidad_hab_km2: 'Densidad de población', lluvia_acum_4: 'Lluvia de 4 semanas',
  umbral_objetivo: 'Umbral de brote', razon_umbral: 'Casos frente al umbral', semana_sin: 'Época del año (seno)', semana_cos: 'Época del año (coseno)',
}
const METRICAS = ['recall', 'precision', 'f1', 'f2', 'auc']
const centro = { textAlign: 'center' }

function Matriz({ m, titulo, nota }) {
  return (
    <section className="tarjeta">
      <header><h2>{titulo}</h2></header>
      <div className="matriz">
        <span /><span className="tenue" style={centro}>Hubo brote</span><span className="tenue" style={centro}>No hubo</span>
        <span className="tenue">Avisó</span><div className="bien"><b className="num">{num(m.vp)}</b>acertó</div><div className="mal"><b className="num">{num(m.fp)}</b>falsa alarma</div>
        <span className="tenue">No avisó</span><div className="mal"><b className="num">{num(m.fn)}</b>brote perdido</div><div className="bien"><b className="num">{num(m.vn)}</b>acertó</div>
      </div>
      <p className="tenue chico" style={{ marginTop: 12 }}>{nota}</p>
    </section>
  )
}

export default function Modelo({ estado }) {
  const [h, setH] = useState(2)
  const [enfermedad, setEnfermedad] = useState('dengue')
  const [datos, error] = useApi('/api/modelo')
  const [tablero] = useApi(`/api/tablero?enfermedad=${enfermedad}`, estado?.conteo?.['alertas-riesgo'])
  const m = datos?.modelos?.find((x) => x.horizonte === h && x.enfermedad === enfermedad)
  const enfermedades = [...new Set((datos?.modelos || []).map((x) => x.enfermedad))]
  if (error) return <div className="vacio"><h2>Modelo no disponible</h2><p>{error}. Vuelve a abrir esta página en unos minutos.</p></div>
  if (!m) return <div className="vacio"><p>Cargando el modelo…</p></div>
  const elegido = m.candidatos[m.algoritmo]
  const filas = [
    ...Object.entries(m.candidatos).map(([a, c]) => [ALGORITMOS[a], c.prueba, a === m.algoritmo]),
    ['Regla simple: si ya hay brote, seguirá', m.ingenuo, false],
  ]
  const importancias = Object.entries(elegido.importancias).slice(0, 8)
  const mayor = importancias[0]?.[1] || 1
  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Detecta el {pct(elegido.prueba.recall)} de los brotes</h1>
          <p className="tenue">{ENFERMEDADES[enfermedad]}: {ALGORITMOS[m.algoritmo]}, con {h} semanas de anticipación, en datos de 2025 y 2026 que no vio al entrenar.</p>
        </div>
        <div className="fila">
          {enfermedades.length > 1 && (
            <select aria-label="Enfermedad" value={enfermedad} onChange={(e) => setEnfermedad(e.target.value)}>
              {enfermedades.map((e) => <option key={e} value={e}>{ENFERMEDADES[e]}</option>)}
            </select>
          )}
          <div className="segmentos" role="group" aria-label="Anticipación">
            {[2, 3, 4].map((x) => <button key={x} aria-pressed={x === h} onClick={() => setH(x)}>{x} semanas</button>)}
          </div>
        </div>
      </div>
      <div className="cuerpo">
        <section className="tarjeta">
          <header><h2>Comparación de modelos</h2><span className="tenue chico">Prueba 2025–2026, {num(m.filas_prueba)} predicciones</span></header>
          <div className="rueda"><table>
            <thead><tr><th>Modelo</th><th className="der">Recall</th><th className="der">Precisión</th><th className="der">F1</th><th className="der">F2</th><th className="der">AUC</th></tr></thead>
            <tbody>{filas.map(([n, p, e]) => (
              <tr key={n}><td style={{ fontWeight: e ? 600 : 400 }}>{n}{e ? ' (elegido)' : ''}</td>{METRICAS.map((k) => <td key={k} className="der num">{p[k] == null ? '—' : p[k].toFixed(2)}</td>)}</tr>
            ))}</tbody>
          </table></div>
          <p className="tenue chico" style={{ marginTop: 12 }}>Un brote sin aviso cuesta más que una falsa alarma, por eso manda el recall y el umbral se ajusta con F2, que le da más peso. El algoritmo y el umbral se eligieron con {(m.anios_validacion || [2023, 2024]).join(' y ')}, nunca con la prueba.</p>
        </section>
        <div className="dos">
          <section className="tarjeta">
            <header><h2>En qué se fija el modelo</h2></header>
            {importancias.map(([v, x]) => (
              <div className="barra-h" key={v}><span>{VARIABLES[v] || v}</span><span className="pista"><i style={{ width: `${(100 * x) / mayor}%` }} /></span><span className="der num">{pct(x)}</span></div>
            ))}
          </section>
          <Matriz m={elegido.prueba} titulo="Aciertos en la prueba" nota={`Avisa cuando la probabilidad llega al ${pct(m.umbral_alto)}.`} />
        </div>
        {tablero && Object.values(tablero.aciertos).some(Boolean) && (
          <Matriz m={tablero.aciertos} titulo="Aciertos de la simulación actual" nota="Suma las tres anticipaciones. Solo cuenta semanas cuyo resultado ya se conoce." />
        )}
      </div>
    </>
  )
}
