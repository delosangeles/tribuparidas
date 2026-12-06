/** Lee contactos tal como llegan por WhatsApp: «Juan Pérez\n+57 300 111 2233», «*Juan* 300-111-2233»,
 * «Contacto: Juan, cel 3001112233», o una tarjeta (vCard) compartida como texto. */

export interface SharedContact {
  name: string;
  /** Tal como se leyó; el servidor lo deja en su formato. */
  phone: string;
  digits: string;
}

// Una secuencia que parece un teléfono: dígitos con espacios, guiones, puntos o paréntesis.
const PHONE_RE = /\+?\(?\d[\d\s().-]{6,}\d/g;
const LABEL_RE = /^(contacto|contact|tel(?:[eé]fono)?|cel(?:ular)?|whats(?:app)?|wsp|wpp|celular|nombre|n[uú]mero|num)\b[\s:.\-–]*/i;

/** ¿Es un celular o fijo colombiano de 10 dígitos (o con 57) o un número con código de país? */
function toDigits(candidate: string): string | null {
  const plus = candidate.trim().startsWith("+");
  const digits = candidate.replace(/\D/g, "");
  if (plus) return digits.length >= 8 && digits.length <= 15 ? digits : null;
  if (digits.length === 10) return `57${digits}`;
  if (digits.length === 12 && digits.startsWith("57")) return digits;
  return null;
}

const TRAILING_LABEL_RE = /(?:^|[\s,;:\-–]+)(?:cel(?:ular)?|tel(?:[eé]fono)?|whats(?:app)?|wsp|wpp|n[uú]mero|num)\s*[:.]?$/i;

function cleanName(raw: string): string {
  let text = raw
    .replace(/[*_~`]/g, " ") // negrita, cursiva y tachado de WhatsApp
    .replace(/[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}\u{FE0F}‍]/gu, " ") // emojis
    .replace(/\s+/g, " ")
    .trim();
  for (let i = 0; i < 3; i++) text = text.replace(LABEL_RE, "").trim(); // «Contacto: Tel:»
  text = text.replace(TRAILING_LABEL_RE, "").trim(); // «Juan, cel»
  return text.replace(/^[\s:;,.\-–—•|/]+|[\s:;,.\-–—•|/]+$/g, "").trim();
}

/** Primer teléfono que haya en un texto, con el resto como nombre. */
function fromLine(line: string): { name: string; phone: string; digits: string } | null {
  for (const match of line.matchAll(PHONE_RE)) {
    const digits = toDigits(match[0]);
    if (!digits) continue;
    const name = cleanName(line.replace(match[0], " "));
    return { name, phone: match[0].trim(), digits };
  }
  return null;
}

function fromVCard(block: string): SharedContact | null {
  const field = (key: string) => block.match(new RegExp(`^${key}[^:\\n]*:(.+)$`, "im"))?.[1]?.trim() ?? "";
  const phone = field("TEL");
  const digits = toDigits(phone);
  const name = cleanName(field("FN") || field("N").split(";").reverse().join(" "));
  return digits ? { name, phone, digits } : null;
}

// «[10:32, 5/12/2026] Ana: …», «[5/12/26, 10:32:15 a. m.] Ana: …» o «5/12/26, 10:32 - Ana: …».
const TIME = String.raw`\d{1,2}:\d{2}(?::\d{2})?(?:\s?[ap]\.?\s?m\.?)?`;
const CHAT_HEADER_RE = new RegExp(String.raw`^\s*\[?(?:${TIME},\s*)?\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}(?:,?\s+${TIME})?\]?\s*[-–]?\s*[^:]{1,40}:\s*`, "i");

/** Todos los contactos que haya en el texto, sin repetir números. Un nombre suelto en una línea se
 *  une con el teléfono de la siguiente («Juan\n300…»). */
export function parseContacts(text: string): SharedContact[] {
  const found: SharedContact[] = [];
  const push = (contact: SharedContact | null) => {
    if (contact && !found.some((c) => c.digits === contact.digits)) found.push(contact);
  };

  const cards = text.match(/BEGIN:VCARD[\s\S]*?END:VCARD/gi) ?? [];
  cards.forEach((card) => push(fromVCard(card)));
  const rest = text.replace(/BEGIN:VCARD[\s\S]*?END:VCARD/gi, "\n");

  let pending = "";
  for (const raw of rest.split(/\r?\n/)) {
    // «[10:32, 5/12/2026] Ana: …» o «5/12/26, 10:32 - Ana: …»: se quita el encabezado del mensaje.
    const line = raw
      .replace(CHAT_HEADER_RE, "")
      .trim();
    if (!line) {
      pending = "";
      continue;
    }
    const hit = fromLine(line);
    if (hit) {
      push({ name: hit.name || cleanName(pending), phone: hit.phone, digits: hit.digits });
      pending = "";
    } else {
      pending = line;
    }
  }
  return found;
}

/** Un solo contacto (el primero), para rellenar el formulario. */
export function parseContact(text: string): SharedContact | null {
  return parseContacts(text)[0] ?? null;
}

/** wa.me al contacto con un saludo ya escrito. */
export function contactWhatsappUrl(phone: string, name: string): string {
  const digits = phone.replace(/\D/g, "");
  if (!digits) return "";
  return `https://wa.me/${digits}?text=${encodeURIComponent(`Hola ${name.split(" ")[0]}, te encontré en el directorio de Tribu Paridas y quisiera más información.`)}`;
}

export function contactTelUrl(phone: string): string {
  return `tel:+${phone.replace(/\D/g, "")}`;
}

export interface ShareableContact {
  name: string;
  phone: string;
  service: string;
  category_name: string;
  city: string;
  recommendations_count: number;
}

/** Mensaje para recomendar un contacto a alguien por WhatsApp: quién es, qué hace y cómo escribirle. */
export function contactShareMessage(contact: ShareableContact): string {
  const what = contact.service.trim() || contact.category_name;
  const where = contact.city.trim() ? ` (${contact.city.trim()})` : "";
  const count = contact.recommendations_count;
  return [
    "¡Hola! 👋 Desde la página de Tribu Paridas te recomiendo a:",
    "",
    `*${contact.name}*`,
    `${what}${where}`,
    "",
    `📱 Puedes escribirle al ${contact.phone}`,
    count > 0 ? `\n💛 ${count === 1 ? "Lo recomienda 1 mamá de la tribu" : `Lo recomiendan ${count} mamás de la tribu`}.` : "",
  ]
    .filter((line, index, all) => line !== "" || (index > 0 && all[index - 1] !== ""))
    .join("\n")
    .trim();
}

/** Abre WhatsApp para elegir a quién mandárselo, con el mensaje ya escrito. */
export function contactShareUrl(contact: ShareableContact): string {
  return `https://wa.me/?text=${encodeURIComponent(contactShareMessage(contact))}`;
}
