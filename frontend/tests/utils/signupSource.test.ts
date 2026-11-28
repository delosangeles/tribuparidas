import { beforeEach, describe, expect, it } from "vitest";
import { cleanSignupSource, getSignupSource, rememberSignupSource } from "~/utils/signupSource";

describe("signupSource", () => {
  beforeEach(() => localStorage.clear());

  it("limpia el valor y lo recorta", () => {
    expect(cleanSignupSource(" Fest-2026 <script>")).toBe("fest-2026script");
    expect(cleanSignupSource(["qr-fest", "otro"])).toBe("qr-fest");
    expect(cleanSignupSource("x".repeat(80))).toHaveLength(60);
  });

  it("guarda el primer origen (first-touch) desde ref o utm_source", () => {
    rememberSignupSource({});
    expect(getSignupSource()).toBe("");
    rememberSignupSource({ utm_source: "fest-2026-11" });
    rememberSignupSource({ ref: "instagram" });
    expect(getSignupSource()).toBe("fest-2026-11");
  });
});
