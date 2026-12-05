import { describe, expect, it } from "vitest";
import { sameSiteUrl } from "../../utils/sameSiteUrl";

const file = "https://tribuparidas.com/media/a.pdf";

describe("sameSiteUrl", () => {
  it("usa el dominio de la página entre www y sin www", () => {
    expect(sameSiteUrl(file, "https://www.tribuparidas.com/x")).toBe("https://www.tribuparidas.com/media/a.pdf");
    expect(sameSiteUrl("https://www.tribuparidas.com/media/a.pdf", "https://tribuparidas.com/x")).toBe(file);
  });

  it("deja igual lo demás", () => {
    expect(sameSiteUrl(file, "https://tribuparidas.com/x")).toBe(file);
    expect(sameSiteUrl("http://localhost:8000/media/a.pdf", "http://localhost:3000/x")).toBe("http://localhost:8000/media/a.pdf");
    expect(sameSiteUrl("https://otro.com/a.pdf", "https://www.tribuparidas.com/")).toBe("https://otro.com/a.pdf");
  });
});
