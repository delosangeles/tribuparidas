import { describe, expect, it } from "vitest";
import { contactTelUrl, contactWhatsappUrl, parseContact, parseContacts } from "../../utils/sharedContact";

describe("contactos pegados desde WhatsApp", () => {
  it("nombre y teléfono en líneas separadas", () => {
    expect(parseContact("Juan Pérez\n+57 300 111 2233")).toMatchObject({ name: "Juan Pérez", digits: "573001112233" });
  });

  it("todo en una línea y con formato de WhatsApp", () => {
    expect(parseContact("*Juan Pérez* 300-111-2233")).toMatchObject({ name: "Juan Pérez", digits: "573001112233" });
    expect(parseContact("Contacto: Juan, cel 3001112233")).toMatchObject({ name: "Juan", digits: "573001112233" });
    expect(parseContact("Doña Rosa - sillas y mesas 📞 311 222 3344")).toMatchObject({ name: "Doña Rosa - sillas y mesas", digits: "573112223344" });
    expect(parseContact("~Carlos Motocarro~: (312) 333 44 55")).toMatchObject({ name: "Carlos Motocarro", digits: "573123334455" });
  });

  it("tarjeta compartida como texto (vCard)", () => {
    const card = "BEGIN:VCARD\nVERSION:3.0\nFN:Ana Gómez\nTEL;type=CELL;waid=573001112233:+57 300 111 2233\nEND:VCARD";
    expect(parseContact(card)).toMatchObject({ name: "Ana Gómez", digits: "573001112233" });
  });

  it("ignora el encabezado del mensaje de un chat exportado", () => {
    expect(parseContact("[10:32, 5/12/2026] Ana: Pedro Plomero 300 111 2233")).toMatchObject({ name: "Pedro Plomero", digits: "573001112233" });
    expect(parseContact("5/12/26, 10:32 a. m. - Ana: Pedro 300 111 2233")).toMatchObject({ name: "Pedro" });
  });

  it("no confunde precios o fechas con teléfonos", () => {
    expect(parseContact("Alquilo mesas a $150.000 el día 2026")).toBeNull();
    expect(parseContact("sin números")).toBeNull();
  });

  it("varios contactos, sin repetir números", () => {
    const list = parseContacts("Juan\n300 111 2233\n\nRosa 311 222 3344\n\nJuan de nuevo +573001112233");
    expect(list.map((c) => [c.name, c.digits])).toEqual([
      ["Juan", "573001112233"],
      ["Rosa", "573112223344"],
    ]);
  });

  it("enlaces de WhatsApp y llamada", () => {
    expect(contactWhatsappUrl("+57 300 111 2233", "Juan Pérez")).toMatch(/^https:\/\/wa\.me\/573001112233\?text=Hola%20Juan/);
    expect(contactTelUrl("+57 300 111 2233")).toBe("tel:+573001112233");
  });
});

import { contactShareMessage, contactShareUrl } from "../../utils/sharedContact";

describe("compartir un contacto por WhatsApp", () => {
  const sillas = { name: "Sillas Doña Rosa", phone: "+57 311 222 3344", service: "Alquiler de sillas y mesas para fiestas", category_name: "Alquiler de sillas y mesas", city: "Cali", recommendations_count: 3 };

  it("arma un mensaje que dice quién es, qué hace y a qué número escribirle", () => {
    const text = contactShareMessage(sillas);
    expect(text).toContain("Desde la página de Tribu Paridas te recomiendo a:");
    expect(text).toContain("*Sillas Doña Rosa*");
    expect(text).toContain("Alquiler de sillas y mesas para fiestas (Cali)");
    expect(text).toContain("+57 311 222 3344");
    expect(text).not.toContain("http"); // WhatsApp ya vuelve tocable el número
    expect(text).toContain("Lo recomiendan 3 mamás de la tribu");
    expect(text).not.toMatch(/undefined|null|\n{3,}/);
  });

  it("se adapta si falta el servicio, la ciudad o las recomendaciones", () => {
    const text = contactShareMessage({ ...sillas, service: " ", city: "", recommendations_count: 1 });
    expect(text).toContain("Alquiler de sillas y mesas\n");
    expect(text).not.toContain("()");
    expect(text).toContain("Lo recomienda 1 mamá de la tribu");
    expect(contactShareMessage({ ...sillas, recommendations_count: 0 })).not.toContain("de la tribu");
  });

  it("el enlace abre WhatsApp con el mensaje codificado", () => {
    const url = contactShareUrl(sillas);
    expect(url.startsWith("https://wa.me/?text=")).toBe(true);
    expect(decodeURIComponent(url.slice("https://wa.me/?text=".length))).toBe(contactShareMessage(sillas));
  });
});
