/** Quita la barra final de una ruta ("/portal/registro/" → "/portal/registro"). En producción nginx
 *  agrega esa barra, y las reglas de rutas públicas/privadas deben tratar igual las dos formas. */
export function normalizePath(path: string): string {
  return path.length > 1 ? path.replace(/\/+$/, "") || "/" : path;
}

// Solo las rutas que empiezan con estos prefijos exigen sesión; el resto del sitio es público.
// /alimentacion-complementaria es público (lectura); solo sus favoritos piden sesión.
const PRIVATE_PREFIXES = ["/dashboard", "/admin", "/festejos", "/informacion", "/directorio-contactos", "/registro", "/portal", "/mi-tarjeta", "/alimentacion-complementaria/favoritos"];
// El registro de emprendedoras del portal es público (crea la cuenta y su emprendimiento en espera).
const PUBLIC_EXCEPTIONS = ["/portal/registro"];

const under = (clean: string, prefix: string) => clean === prefix || clean.startsWith(`${prefix}/`);

/** Módulos con apertura temporal sin sesión: prefijo de ruta → clave de su FeatureFlag. */
export const TEMPORARY_PUBLIC: Record<string, string> = { "/informacion": "informacion_module", "/directorio-contactos": "directorio_module" };

export function temporaryPublicFlag(path: string): string | undefined {
  const clean = normalizePath(path);
  return Object.entries(TEMPORARY_PUBLIC).find(([prefix]) => under(clean, prefix))?.[1];
}

export function isPrivatePath(path: string): boolean {
  const clean = normalizePath(path);
  if (PUBLIC_EXCEPTIONS.includes(clean)) return false;
  return PRIVATE_PREFIXES.some((prefix) => under(clean, prefix));
}
