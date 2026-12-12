import { describe, expect, it } from "vitest";
import { cleanAnalyticsPath } from "../../utils/analyticsPath";

describe("ruta que va a la analítica", () => {
  it("no guarda lo que se busca en el directorio ni en información de interés", () => {
    expect(cleanAnalyticsPath("/directorio-contactos?q=juan+perez&category=domicilios")).toBe("/directorio-contactos");
    expect(cleanAnalyticsPath("/directorio-contactos/?q=3001112233")).toBe("/directorio-contactos/");
    expect(cleanAnalyticsPath("/informacion?q=apartamento&page=2")).toBe("/informacion");
    expect(cleanAnalyticsPath("/informacion/12")).toBe("/informacion/12");
  });

  it("conserva lo demás y quita los enlaces privados", () => {
    expect(cleanAnalyticsPath("/blog?category=lecturas")).toBe("/blog?category=lecturas");
    expect(cleanAnalyticsPath("/eventos/fest/inscripcion?token=abc")).toBe("/eventos/fest/inscripcion");
    expect(cleanAnalyticsPath("/directorios?q=x")).toBe("/directorios?q=x");
  });
});
