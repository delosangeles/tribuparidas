import { describe, expect, it } from "vitest";
import type { Festejo } from "../../types";
import { countByKind, groupByDay, monthMatrix } from "../../utils/festejosCalendar";

const f = (kind: Festejo["kind"], event_date: string) => ({ kind, event_date }) as Festejo;

describe("calendario de festejos", () => {
  it("arma las semanas de lunes a domingo", () => {
    const december = monthMatrix(2026, 11); // 1 de diciembre de 2026 es martes
    expect(december[0]).toEqual([null, "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"]);
    expect(december.flat().filter(Boolean)).toHaveLength(31);
    expect(december.every((week) => week.length === 7)).toBe(true);
    expect(monthMatrix(2028, 1).flat().filter(Boolean)).toHaveLength(29);
  });

  it("agrupa por día con los cumpleaños primero y cuenta por tipo", () => {
    const items = [f("monthiversary", "2026-12-01"), f("mother_birthday", "2026-12-01"), f("monthiversary", "2026-12-02")];
    expect(groupByDay(items).get("2026-12-01")!.map((x) => x.kind)).toEqual(["mother_birthday", "monthiversary"]);
    expect(countByKind(items)).toEqual([
      { kind: "mother_birthday", total: 1 },
      { kind: "monthiversary", total: 2 },
    ]);
  });
});
