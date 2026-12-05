import { describe, expect, it } from "vitest";
import type { TreasuryAccount } from "../../types/tesoreria";
import { parseCOP, todayInColombia, totalsBy } from "../../utils/treasury";

const account = (holder_name: string, entity: string, balance: number) => ({ holder_name, entity, balance }) as TreasuryAccount;

describe("tesorería", () => {
  it("lee valores escritos a mano", () => {
    expect(parseCOP("$ 1.250.000")).toBe(1250000);
    expect(parseCOP("-500")).toBe(-500);
    expect(parseCOP("0")).toBe(0);
    expect(parseCOP("  ")).toBeNull();
  });

  it("usa la fecha de Colombia", () => {
    expect(todayInColombia(new Date("2026-12-05T03:00:00Z"))).toBe("2026-12-04");
  });

  it("suma por persona y por entidad", () => {
    const accounts = [account("Laura", "Nequi", 100), account("laura ", "Efectivo", 50), account("Ana", "nequi", 200)];
    expect(totalsBy(accounts, "holder_name")).toEqual([
      { label: "Ana", total: 200 },
      { label: "Laura", total: 150 },
    ]);
    expect(totalsBy(accounts, "entity")[0]).toEqual({ label: "Nequi", total: 300 });
  });
});
