/** El sitio responde en `tribuparidas.com` y en `www.`, pero la API entrega los
 * archivos con un solo dominio. Leer uno desde el otro lo bloquea el navegador
 * (CORS), así que se pide en el mismo dominio donde está la persona. Cualquier
 * otro origen (p. ej. el backend en desarrollo) se deja igual. */
export function sameSiteUrl(url: string, pageUrl: string): string {
  let file: URL;
  let page: URL;
  try {
    page = new URL(pageUrl);
    file = new URL(url, page);
  } catch {
    return url;
  }
  const bare = (host: string) => host.replace(/^www\./, "");
  if (file.origin === page.origin || file.protocol !== page.protocol || bare(file.host) !== bare(page.host)) return url;
  return `${page.origin}${file.pathname}${file.search}${file.hash}`;
}
