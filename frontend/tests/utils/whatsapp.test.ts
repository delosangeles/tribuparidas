import { describe, expect, it } from "vitest";
import { passwordResetWhatsappMessage, passwordResetWhatsappUrl } from "~/utils/whatsapp";

describe("passwordResetWhatsappUrl", () => {
  it("arma el wa.me con el correo y la solicitud de cambio de contraseña", () => {
    const url = passwordResetWhatsappUrl("+57 300 123 4567", " ana@correo.com ");
    expect(url.startsWith("https://wa.me/573001234567?text=")).toBe(true);
    const text = decodeURIComponent(url.split("?text=")[1]);
    expect(text).toBe(passwordResetWhatsappMessage("ana@correo.com"));
    expect(text).toContain("ana@correo.com");
    expect(text).toContain("cambio de contraseña");
  });

  it("devuelve vacío si no hay número configurado en Ajustes", () => {
    expect(passwordResetWhatsappUrl("", "ana@correo.com")).toBe("");
  });
});
