// Páginas donde lo que sigue al «?» es lo que la persona busca (nombres, teléfonos…):
// a la analítica va solo la página, nunca la búsqueda. El servidor repite la regla.
const PATHS_WITHOUT_QUERY = ["/directorio-contactos", "/informacion"];

export function cleanAnalyticsPath(path: string): string {
  const base = path.split(/[?#]/)[0];
  if (PATHS_WITHOUT_QUERY.some((prefix) => base === prefix || base.startsWith(`${prefix}/`))) return base;
  // Los enlaces privados (?token=…) tampoco se mandan.
  return path.replace(/([?&])token=[^&#]*&?/, "$1").replace(/[?&]$/, "");
}
