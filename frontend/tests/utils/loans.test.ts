import { describe, expect, it } from "vitest";
import { installmentPreview, interestFromPercent } from "../../utils/loans";

describe("préstamos", () => {
  it("divide monto e interés igual que el servidor", () => {
    expect(installmentPreview(1_000_000, 100_000, 3)).toEqual({ each: 366_666, last: 366_668 });
    expect(installmentPreview(500, 0, 1)).toEqual({ each: 500, last: 500 });
    expect(installmentPreview(0, 100, 3)).toBeNull();
    expect(installmentPreview(100, 0, 0)).toBeNull();
  });

  it("convierte un porcentaje a interés en pesos", () => {
    expect(interestFromPercent(1_000_000, 10)).toBe(100_000);
    expect(interestFromPercent(333_333, 2.5)).toBe(8333);
  });
});
