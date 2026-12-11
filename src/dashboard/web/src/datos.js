import { useEffect, useState } from 'react'

export const NIVELES = { alto: 'Alto', medio: 'Medio', bajo: 'Bajo', nada: 'Sin predicción' }
export const ENFERMEDADES = { dengue: 'Dengue', leptospirosis: 'Leptospirosis' }

export const pct = (v) => (v == null ? '—' : `${Math.round(v * 100)} %`)
export const num = (v, d = 0) => (v == null ? '—' : v.toLocaleString('es-EC', { maximumFractionDigits: d }))
export const casos = (v) => `${num(v)} ${v === 1 ? 'caso' : 'casos'}`
export const se = (s) => (s ? `SE ${s.semana} de ${s.anio}` : '—')

const dia = new Intl.DateTimeFormat('es-EC', { day: 'numeric', month: 'short', timeZone: 'UTC' })
export const fechas = (s) => (s ? `${dia.format(new Date(s.desde))} – ${dia.format(new Date(s.hasta))}` : '')

// Estado en vivo: el servidor empuja los cambios; si se corta, el navegador reconecta solo.
export function useEstado() {
  const [estado, setEstado] = useState(null)
  const [conectado, setConectado] = useState(true)
  useEffect(() => {
    const fuente = new EventSource('/api/eventos')
    fuente.onmessage = (e) => { setEstado(JSON.parse(e.data)); setConectado(true) }
    fuente.onerror = () => setConectado(false)
    return () => fuente.close()
  }, [])
  return [estado, conectado]
}

// Al recargar conserva la vista anterior: nada parpadea mientras avanza la simulación.
export function useApi(ruta, clave) {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let vigente = true
    fetch(ruta)
      .then((r) => (r.ok ? r.json() : r.json().then((j) => Promise.reject(new Error(j.detail || 'Error del servidor')))))
      .then((j) => { if (vigente) { setDatos(j); setError(null) } })
      .catch((e) => vigente && setError(e.message))
    return () => { vigente = false }
  }, [ruta, clave])
  return [datos, error]
}

export const mandar = (accion, velocidad) =>
  fetch('/api/replay', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ accion, velocidad }) })
