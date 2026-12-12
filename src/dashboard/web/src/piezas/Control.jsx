import { Pause, Play, RotateCcw } from 'lucide-react'
import { mandar } from '../datos.js'
import Selector from './Selector.jsx'

const VELOCIDADES = [[6, 'Lenta'], [3, 'Normal'], [1, 'Rápida'], [0, 'Máxima']]
const TEXTO = { pausado: 'Continuar', terminado: 'Repetir simulación', detenido: 'Iniciar simulación', corriendo: 'Pausar' }

// Orden: acción principal, velocidad y, al final, reiniciar. Vive en la barra superior: afecta a todas las páginas.
export default function Control({ replay, compacto }) {
  if (!replay) return null
  const { estado, posicion, velocidad } = replay
  const corriendo = estado === 'corriendo'
  return (
    <div className={`fila control ${compacto ? 'compacto' : ''}`} role="group" aria-label="Simulación">
      <button className="boton primario" onClick={() => mandar(corriendo ? 'pausar' : 'iniciar')} aria-label={TEXTO[estado]}>
        {corriendo ? <Pause size={16} /> : <Play size={16} />}<span className="texto">{TEXTO[estado]}</span>
      </button>
      <Selector etiqueta="Velocidad de la simulación" valor={velocidad} opciones={VELOCIDADES} onCambio={(v) => mandar('velocidad', v)} />
      {posicion > 0 && <button className="boton" onClick={() => mandar('reiniciar')} aria-label="Reiniciar"><RotateCcw size={16} /><span className="texto">Reiniciar</span></button>}
    </div>
  )
}
