import { describe, expect, it } from "vitest";
import { expiryLabel, infoWhatsappUrl, safeLink } from "../../utils/informacion";

describe("información de interés", () => {
  it("arma el enlace de WhatsApp solo con los dígitos", () => {
    expect(infoWhatsappUrl("+57 300 111 2233", "Cajera")).toMatch(/^https:\/\/wa\.me\/573001112233\?text=/);
    expect(infoWhatsappUrl("", "Cajera")).toBe("");
  });

  it("solo deja pasar enlaces web", () => {
    expect(safeLink("https://ejemplo.com/vacante")).toBe("https://ejemplo.com/vacante");
    expect(safeLink("javascript:alert(1)")).toBe("");
    expect(safeLink("no es un enlace")).toBe("");
  });

  it("describe el vencimiento", () => {
    expect(expiryLabel(null, false)).toBe("");
    expect(expiryLabel("2026-01-15", true)).toBe("Vencida");
    expect(expiryLabel("2026-01-15", false)).toBe("Vence el 15 de enero");
  });
});
