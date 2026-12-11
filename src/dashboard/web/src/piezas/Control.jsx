import { Pause, Play, RotateCcw } from 'lucide-react'
import { mandar } from '../datos.js'

const VELOCIDADES = [[6, 'Lenta'], [3, 'Normal'], [1, 'Rápida'], [0, 'Máxima']]
const TEXTO = { pausado: 'Continuar', terminado: 'Repetir simulación', detenido: 'Iniciar simulación', corriendo: 'Pausar' }

export default function Control({ replay }) {
  if (!replay) return null
  const { estado, posicion, velocidad } = replay
  const corriendo = estado === 'corriendo'
  return (
    <div className="fila">
      <select aria-label="Velocidad de la simulación" value={velocidad} onChange={(e) => mandar('velocidad', Number(e.target.value))}>
        {VELOCIDADES.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
      </select>
      {posicion > 0 && <button className="boton" onClick={() => mandar('reiniciar')}><RotateCcw size={16} />Reiniciar</button>}
      <button className="boton primario" onClick={() => mandar(corriendo ? 'pausar' : 'iniciar')}>
        {corriendo ? <Pause size={16} /> : <Play size={16} />}{TEXTO[estado]}
      </button>
    </div>
  )
}
