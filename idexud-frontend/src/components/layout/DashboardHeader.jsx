/**
 * DashboardHeader: encabezado de las pantallas principales.
 *
 * Antes era una banda oscura con degradado, círculos decorativos y una etiqueta
 * en mayúsculas sobre el título (repetía lo que ya dice la barra superior y
 * empujaba la tabla a media pantalla). Ahora es claro y compacto: título,
 * descripción, acciones a la derecha y las cifras en una fila.
 *
 * Props:
 *   title      string               Título principal (h1)
 *   subtitle   string               Descripción corta
 *   stats      {label,value,desc}[] Cifras de la fila inferior
 *   children   node                 Acciones (botones)
 *   breadcrumb, accent, accent2     Se aceptan por compatibilidad; ya no se dibujan.
 */
export default function DashboardHeader({ title, subtitle, stats = [], children }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h1 className="font-titular text-2xl md:text-[28px] font-bold text-gray-900 leading-tight [overflow-wrap:break-word]">
            {title}
          </h1>
          {subtitle && (
            <p className="text-sm text-gray-600 mt-1 max-w-2xl leading-relaxed">{subtitle}</p>
          )}
        </div>

        {children && (
          <div className="flex items-center flex-wrap gap-2">{children}</div>
        )}
      </div>

      {stats.length > 0 && (
        <dl className="mt-5 flex flex-wrap bg-white border border-gray-200 rounded-xl">
          {stats.map((s) => (
            <div
              key={s.label}
              className="flex-1 min-w-[140px] px-5 py-3 border-gray-200 [&:not(:first-child)]:border-l"
            >
              <dt className="text-xs text-gray-600">{s.label}</dt>
              {s.value != null ? (
                <dd className="text-2xl font-semibold text-gray-900 leading-tight tabular-nums mt-0.5">{s.value}</dd>
              ) : (
                <dd className="w-10 h-7 mt-0.5 bg-gray-100 rounded motion-safe:animate-pulse" aria-label="Cargando" />
              )}
              {s.desc && <dd className="text-xs text-gray-500 mt-0.5">{s.desc}</dd>}
            </div>
          ))}
        </dl>
      )}
    </header>
  );
}
