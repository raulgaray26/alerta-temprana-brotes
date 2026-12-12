import { Activity, BrainCircuit, Database, ExternalLink, Map as Mapa, Moon, PanelLeft, Sun, Zap } from 'lucide-react'
import { useState } from 'react'
import { se, useApi, useEstado } from './datos.js'
import Control from './piezas/Control.jsx'
import Flujo from './paginas/Flujo.jsx'
import Modelo from './paginas/Modelo.jsx'
import Riesgo from './paginas/Riesgo.jsx'

const PAGINAS = [
  ['riesgo', 'Riesgo', Mapa, Riesgo],
  ['flujo', 'Flujo en vivo', Activity, Flujo],
  ['modelo', 'Modelo', BrainCircuit, Modelo],
]
const CLUSTER = [
  ['HDFS', 'http://localhost:9870/explorer.html#/', Database],
  ['Spark', 'http://localhost:8080', Zap],
  ['Spark Streaming', 'http://localhost:4040', Zap],
]

export default function App() {
  const [pagina, setPagina] = useState(location.hash.slice(1) || 'riesgo')
  const [lateral, setLateral] = useState(true)
  const [menu, setMenu] = useState(false)
  const [tema, setTema] = useState(document.documentElement.dataset.tema)
  const [estado, conectado] = useEstado()
  const [provincias] = useApi('/api/provincias')
  const [, titulo, , Vista] = PAGINAS.find((p) => p[0] === pagina) || PAGINAS[0]

  const ir = (p) => { setPagina(p); setMenu(false); history.replaceState(null, '', `#${p}`) }
  const alternarTema = () => {
    const nuevo = tema === 'oscuro' ? 'claro' : 'oscuro'
    document.documentElement.dataset.tema = nuevo
    localStorage.setItem('tema', nuevo)
    setTema(nuevo)
  }
  const alternarLateral = () => (matchMedia('(max-width: 860px)').matches ? setMenu(!menu) : setLateral(!lateral))

  return (
    <div className={`app ${lateral ? '' : 'sin-lateral'} ${menu ? 'con-menu' : ''}`}>
      <aside className="lateral">
        <div>
          <div className="marca">
            <svg width="32" height="32" viewBox="0 0 24 24" aria-hidden="true">
              <rect width="24" height="24" rx="6" fill="var(--primario)" />
              <path d="M5 13h3l2-6 4 11 2-5h3" fill="none" stroke="var(--primario-texto)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>Alerta temprana<br /><span className="tenue chico" style={{ fontWeight: 400 }}>Brotes en Ecuador</span></span>
          </div>
          <nav aria-label="Principal">
            <div className="grupo">Sistema</div>
            {PAGINAS.map(([id, nombre, Icono]) => (
              <button key={id} className="nav" aria-current={pagina === id ? 'page' : undefined} onClick={() => ir(id)}>
                <Icono size={18} strokeWidth={1.75} />{nombre}
              </button>
            ))}
            <div className="grupo" style={{ marginTop: 16 }}>Clúster</div>
            {CLUSTER.map(([n, u, Icono]) => (
              <a key={n} className="nav" href={u} target="_blank" rel="noreferrer">
                <Icono size={18} strokeWidth={1.75} />{n}<ExternalLink className="fuera" size={14} aria-label="abre otra pestaña" />
              </a>
            ))}
          </nav>
          <div className="pie">Prototipo académico. No es una alerta oficial del MSP.</div>
        </div>
      </aside>
      <main className="principal">
        <div className="barra">
          <button className="icono" onClick={alternarLateral} aria-label="Mostrar u ocultar el menú"><PanelLeft size={20} strokeWidth={1.75} /></button>
          <div className="sep" />
          <span className="tenue">{titulo}</span>
          <div className="barra-derecha">
            <Control replay={estado?.replay} compacto />
            <div className="pildora num">{conectado ? 'Semana simulada' : 'Sin conexión'}<span>{se(estado?.emision)}</span></div>
          </div>
          <button className="icono" onClick={alternarTema} aria-label={tema === 'oscuro' ? 'Usar modo claro' : 'Usar modo oscuro'}>
            {tema === 'oscuro' ? <Sun size={19} strokeWidth={1.75} /> : <Moon size={19} strokeWidth={1.75} />}
          </button>
        </div>
        <div className="marco"><div className="hoja"><Vista estado={estado} provincias={provincias} /></div></div>
      </main>
    </div>
  )
}
