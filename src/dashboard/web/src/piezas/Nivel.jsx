import { Circle, CircleAlert, CircleDashed, TriangleAlert } from 'lucide-react'
import { NIVELES } from '../datos.js'

const ICONOS = { alto: TriangleAlert, medio: CircleAlert, bajo: Circle, nada: CircleDashed }

// Icono y texto además del color: el nivel se entiende sin distinguir colores.
export default function Nivel({ nivel }) {
  const n = nivel || 'nada'
  const Icono = ICONOS[n]
  return <span className={`nivel ${n}`}><Icono size={14} strokeWidth={2} aria-hidden="true" />{n === 'nada' ? 'Sin dato' : NIVELES[n]}</span>
}
