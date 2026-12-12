import { useEffect, useRef } from 'react'
import TomSelect from 'tom-select/base'
import 'tom-select/dist/css/tom-select.css'

// Select con Tom Select. opciones: [[valor, texto], ...]. React no toca el <select>; Tom Select lo maneja.
export default function Selector({ etiqueta, valor, opciones, onCambio }) {
  const select = useRef(null)
  const ts = useRef(null)
  const ultimo = useRef({ opciones, onCambio })
  ultimo.current = { opciones, onCambio }
  const firma = JSON.stringify(opciones)

  useEffect(() => {
    const t = new TomSelect(select.current, {
      options: ultimo.current.opciones.map(([v, n]) => ({ value: String(v), text: n })),
      items: [String(valor)],
      controlInput: null,
      maxOptions: null,
      onChange: (v) => {
        const o = ultimo.current.opciones.find(([x]) => String(x) === v)
        if (o) ultimo.current.onCambio(o[0])
      },
    })
    t.focus_node.setAttribute('aria-label', etiqueta)
    ts.current = t
    return () => { t.destroy(); ts.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const t = ts.current
    if (!t) return
    t.clearOptions()
    t.addOptions(opciones.map(([v, n]) => ({ value: String(v), text: n })))
    t.setValue(String(valor), true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firma])

  useEffect(() => {
    const t = ts.current
    if (t && t.getValue() !== String(valor)) t.setValue(String(valor), true)
  }, [valor])

  return <span className="selector"><select ref={select} aria-label={etiqueta} /></span>
}
