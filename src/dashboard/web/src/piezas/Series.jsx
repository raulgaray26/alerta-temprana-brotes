import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fechas, num, se } from '../datos.js'

const MARGEN = { top: 8, right: 12, bottom: 0, left: 0 }

function Globo({ active, payload }) {
  const p = active && payload?.[0]?.payload
  if (!p) return null
  return (
    <div className="globo" style={{ position: 'static' }}>
      <div style={{ fontWeight: 500 }}>{se(p)}</div>
      <div className="tenue">{fechas(p)}</div>
      <div><b className="num">{num(p.casos)}</b> {p.casos === 1 ? 'caso' : 'casos'}</div>
      <div><b className="num">{num(p.lluvia)}</b> mm de lluvia</div>
      {p.umbral != null && <div className="tenue">Umbral de brote: {num(p.umbral, 1)}</div>}
    </div>
  )
}

// Casos y lluvia usan paneles separados con el mismo eje de tiempo: dos escalas en un solo
// gráfico sugieren relaciones que los datos no muestran.
export default function Series({ puntos, actual }) {
  const porIndice = Object.fromEntries(puntos.map((p) => [p.indice, p]))
  const saltos = puntos.length > 160 ? [1, 27] : [1, 14, 27, 40]
  const eje = {
    dataKey: 'indice', type: 'number', domain: ['dataMin', 'dataMax'], tickLine: false, axisLine: { stroke: 'var(--borde)' }, minTickGap: 18,
    ticks: puntos.filter((p) => saltos.includes(p.semana)).map((p) => p.indice),
    tickFormatter: (i) => (porIndice[i]?.semana === 1 ? String(porIndice[i].anio) : `SE ${porIndice[i]?.semana}`),
  }
  const ejeY = { width: 48, tickLine: false, axisLine: false, tickCount: 4, tickFormatter: (v) => num(v) }
  return (
    <div>
      <div className="grafico-titulo">
        <span><i style={{ borderColor: 'var(--casos)' }} />Casos por semana</span>
        <span><i style={{ borderColor: 'var(--umbral)', borderTopStyle: 'dashed', borderTopWidth: 2 }} />Umbral de brote</span>
      </div>
      <ResponsiveContainer width="100%" height={230}>
        <ComposedChart data={puntos} syncId="serie" margin={MARGEN}>
          <CartesianGrid vertical={false} stroke="var(--rejilla)" />
          <XAxis {...eje} tick={false} height={6} /><YAxis {...ejeY} />
          <Area dataKey="casos" stroke="var(--casos)" strokeWidth={2} fill="var(--casos)" fillOpacity={0.12} isAnimationActive={false} activeDot={{ r: 4 }} />
          <Line dataKey="umbral" stroke="var(--umbral)" strokeWidth={1.5} strokeDasharray="5 4" dot={false} activeDot={false} isAnimationActive={false} />
          {actual && <ReferenceLine x={actual.indice} stroke="var(--texto-2)" label={{ value: 'Hoy', position: 'insideTopRight', fontSize: 12, fill: 'var(--texto-2)' }} />}
          <Tooltip content={<Globo />} cursor={{ stroke: 'var(--texto-2)', strokeDasharray: '3 3' }} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <div className="grafico-titulo"><span><i style={{ borderColor: 'var(--lluvia)' }} />Lluvia por semana (mm)</span></div>
      <ResponsiveContainer width="100%" height={150}>
        <BarChart data={puntos} syncId="serie" margin={MARGEN}>
          <CartesianGrid vertical={false} stroke="var(--rejilla)" />
          <XAxis {...eje} /><YAxis {...ejeY} tickCount={3} />
          <Bar dataKey="lluvia" fill="var(--lluvia)" radius={[2, 2, 0, 0]} maxBarSize={14} isAnimationActive={false} />
          <Tooltip content={() => null} cursor={{ fill: 'var(--activo)', fillOpacity: 0.5 }} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
