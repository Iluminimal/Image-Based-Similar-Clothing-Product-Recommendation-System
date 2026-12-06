import { describe, expect, it } from "vitest";
import messages from "../../messages/mn";
import { shopMessages } from "./client-messages";

const sources = import.meta.glob<string>(["../**/*.{ts,tsx}", "!../**/*.test.{ts,tsx}"], {
  query: "?raw",
  import: "default",
  eager: true,
});

describe("shopMessages", () => {
  it("drops the admin catalogue and keeps every other one", () => {
    const sent = shopMessages(messages);

    expect(sent).not.toHaveProperty("admin");
    expect(Object.keys(sent).sort()).toEqual(Object.keys(messages).filter((key) => key !== "admin").sort());
    expect(messages).toHaveProperty("admin");
  });

  // Энэ тест унавал дэлгүүрийн хуудсанд орчуулгын оронд түлхүүрийн нэр харагдах байсан гэсэн үг.
  it("is safe: only the admin area reads the admin catalogue", () => {
    const adminArea = /\/(features|app|components)\/admin\//;
    const outside = Object.entries(sources)
      .filter(([path]) => !adminArea.test(path))
      .filter(([, code]) => /(useTranslations|getTranslations)\(\s*["']admin\b|\bt\(\s*[`"']admin\./.test(code))
      .map(([path]) => path);

    expect(Object.keys(sources).length).toBeGreaterThan(100);
    expect(outside).toEqual([]);
  });

  it("is safe: the shop does not import the admin screens", () => {
    const adminArea = /\/(features|app|components)\/admin\/|\/test\//;
    const outside = Object.entries(sources)
      .filter(([path]) => !adminArea.test(path))
      .filter(([, code]) => /from\s+["']@\/(features|components)\/admin\//.test(code))
      .map(([path]) => path);

    expect(outside).toEqual([]);
  });
});
