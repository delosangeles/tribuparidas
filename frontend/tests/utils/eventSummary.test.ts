import { describe, expect, it } from "vitest";
import { buildMessage, groupTotal, unitFromLabel } from "../../utils/eventSummary";

const palmira = {
  name: "Palmira",
  people: [
    { id: 1, name: "Ana", status: "pending" as const, counts: { "7": 2 } },
    { id: 2, name: "Bea", status: "approved" as const, counts: { "7": 1 } },
  ],
  totals: { "7": 3 },
};
const base = { title: "CIERRE DE AÑO", groupLabel: "Sede", intro: "Confirmadas:", footer: "", countFieldId: 7, unit: "personas adultas" };

describe("mensaje de WhatsApp por grupo", () => {
  it("arma la lista con acompañantes y el total del campo numérico", () => {
    expect(buildMessage(palmira, base)).toBe(
      ["🎄 *CIERRE DE AÑO* 🤍", "📍 Sede: *Palmira*", "", "Confirmadas:", "", "1. Ana (+1)", "2. Bea", "", "👥 Total: *3 personas adultas*"].join("\n"),
    );
  });
  it("sin campo numérico cuenta una persona por inscrita y sin agrupar omite la sede", () => {
    const text = buildMessage(palmira, { ...base, countFieldId: null, groupLabel: "", footer: "Gracias" });
    expect(text).not.toContain("📍");
    expect(text).toContain("1. Ana\n2. Bea");
    expect(text).toContain("Total: *2 personas adultas*");
    expect(text.endsWith("Gracias")).toBe(true);
    expect(groupTotal(palmira, null)).toBe(2);
  });
  it("un grupo vacío lo dice", () => {
    expect(buildMessage({ name: "Cali", people: [], totals: { "7": 0 } }, base)).toContain("Todavía no hay inscritas.");
  });
  it("saca la unidad del nombre del campo", () => {
    expect(unitFromLabel("Cantidad de personas ADULTAS")).toBe("personas adultas");
  });
});
