// Control con su nombre encima, para no repetir la palabra en cada botón.
export default function Campo({ etiqueta, children }) {
  return (
    <div className="campo">
      <span>{etiqueta}</span>
      {children}
    </div>
  )
}
