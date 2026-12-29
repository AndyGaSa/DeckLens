import { test, expect, afterEach } from "bun:test";
import { initLanguage, locale, tr } from "./static/language.js";
import { marketLink, showPrices } from "./static/prices.js";
import { rectify } from "./static/quad.js";
import { readFileSync } from "node:fs";
afterEach(() => {
  delete globalThis.document;
  delete globalThis.localStorage;
});
test("Shared previews retain the title and build markers", () => {
  const html = readFileSync("static/index.html", "utf8");
  expect(html).toContain("<title>DeckLens · One Piece TCG</title>");
  expect(html).toContain("<!--BUILD-->");
});
test("Card links reject invalid identifiers", () => {
  expect(marketLink("OP09-113")).toContain("/cards/OP09-113");
  for (const code of ["", "OP01-001?x", "OP01-1", "../OP01-101"]) expect(marketLink(code)).toBe("");
});
test("Prices use quantities, mark missing cards and reuse the fetched set", async () => {
  const panel = { isConnected: true, setAttribute() {} };
  globalThis.document = { querySelector: () => panel, querySelectorAll: () => [] };
  let calls = 0;
  const api = async () => {
    calls++;
    return { cents: { "OP09-113": 150 } };
  };
  await showPrices({ "OP09-113": 2, "OP09-001": 1 }, api);
  expect(panel.textContent).toContain("3,00");
  expect(panel.textContent).toContain("Parcial");
  await showPrices({ "OP09-113": 1 }, api);
  expect(calls).toBe(1);
  expect(panel.textContent).not.toContain("Parcial");
});
test("Language picker updates visible labels, locale and stored choice", () => {
  const picker = { setAttribute() {} },
    label = { textContent: "Compartir mazo" };
  globalThis.document = { querySelector: () => picker, querySelectorAll: () => [label], documentElement: {} };
  const saved = {};
  globalThis.localStorage = { setItem: (k, v) => (saved[k] = v) };
  let updates = 0;
  initLanguage(() => updates++);
  for (const [code, expected] of [
    ["en", "en-GB"],
    ["ja", "ja-JP"],
    ["es", "es-ES"],
  ]) {
    picker.value = code;
    picker.onchange();
    expect(locale()).toBe(expected);
    expect(label.textContent).toBe(tr("Compartir mazo"));
    expect(saved["dl.language"]).toBe(code);
  }
  expect(updates).toBe(3);
});
test("Perspective correction preserves corner order and card proportions", () => {
  let pixels;
  const context = {
    createImageData: (w, h) => ({ data: new Uint8Array(w * h * 4) }),
    putImageData: (img) => (pixels = img.data),
  };
  globalThis.document = { createElement: () => ({ getContext: () => context }) };
  const source = {
    getContext: () => ({
      getImageData: () => ({ data: [1, 0, 0, 255, 2, 0, 0, 255, 3, 0, 0, 255, 4, 0, 0, 255] }),
    }),
  };
  const out = rectify(source, [
    [0, 0],
    [2, 0],
    [2, 2],
    [0, 2],
  ]);
  expect([out.width, out.height]).toEqual([210, 294]);
  expect([0, 209, 210 * 293, 210 * 294 - 1].map((i) => pixels[4 * i])).toEqual([1, 2, 3, 4]);
});
