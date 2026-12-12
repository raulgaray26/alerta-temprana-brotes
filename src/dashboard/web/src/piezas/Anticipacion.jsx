import Campo from './Campo.jsx'

export default function Anticipacion({ valor, onCambio }) {
  return (
    <Campo etiqueta="Semanas de anticipación">
      <div className="segmentos numeros" role="group" aria-label="Semanas de anticipación">
        {[2, 3, 4].map((h) => <button key={h} aria-pressed={h === valor} onClick={() => onCambio(h)}>{h}</button>)}
      </div>
    </Campo>
  )
}
