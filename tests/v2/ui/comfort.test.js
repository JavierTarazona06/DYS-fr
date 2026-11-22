import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { FONTS, loadable, look, SLIDERS } from "../../../ui/comfort.js";
import { DEFAULT_SETTINGS } from "../../../ui/contracts.js";
import { createSession } from "../../../ui/session.js";
import { createSettings } from "../../../ui/settings.js";

const read = (path) => readFileSync(new URL(`../../../${path}`, import.meta.url), "utf8");
const css = read("ui/styles/comfort.css");
const themes = Object.fromEntries([...css.matchAll(/\[data-theme="(\w+)"\] \{([^}]+)\}/g)]
  .map(([, name, body]) => [name, Object.fromEntries([...body.matchAll(/--([\w-]+): (#[0-9a-f]{6})/g)].map(([, key, value]) => [key, value]))]));

const channels = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
function luminance(rgb) {
  const [r, g, b] = rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(one, other) {
  const [low, high] = [luminance(one), luminance(other)].sort((a, b) => a - b);
  return (high + 0.05) / (low + 0.05);
}
const mix = (over, under, share) => channels(over).map((v, i) => v * share + channels(under)[i] * (1 - share));

test("the measure of contrast is the one of WCAG", () => {
  assert.equal(contrast([0, 0, 0], [255, 255, 255]), 21);
  assert.equal(contrast(channels("#767676"), channels("#ffffff")).toFixed(2), "4.54");
});

test("four themes, and all define the same variables", () => {
  assert.deepEqual(Object.keys(themes), ["creme", "clair", "sombre", "contraste"]);
  for (const theme of Object.values(themes)) assert.deepEqual(Object.keys(theme), Object.keys(themes.creme));
  assert.equal(Object.keys(themes.creme).length, 10);
});

for (const [name, theme] of Object.entries(themes)) {
  test(`WCAG 2.2 in ${name}`, () => {
    const least = name === "contraste" ? 7 : 4.5;       // AAA or AA
    const weak = [];
    const check = (what, ratio, limit) => { if (ratio < limit) weak.push(`${what}: ${ratio.toFixed(2)} < ${limit}`); };
    for (const under of ["paper", "field"]) {
      for (const text of ["ink", "soft", "accent", "doubt"]) check(`${text} on ${under}`, contrast(channels(theme[text]), channels(theme[under])), least);
      for (const shape of ["line", "focus", "change"]) check(`${shape} on ${under}`, contrast(channels(theme[shape]), channels(theme[under])), 3);
    }
    check("text of a full button", contrast(channels(theme["on-accent"]), channels(theme.accent)), least);
    for (const hover of ["change", "doubt"]) {          // .mark:hover tints the field 14 %
      for (const text of ["ink", "soft"]) check(`${text} on a hovered ${hover}`, contrast(channels(theme[text]), mix(theme[hover], theme.field, 0.14)), 4.5);
    }
    assert.deepEqual(weak, []);
  });
}

test("what the page wears comes only from the settings", () => {
  assert.deepEqual(look({ ...DEFAULT_SETTINGS, theme: "sombre", font_size: 28, word_spacing: 0.2 }), {
    data: { theme: "sombre", font: "lexend" },
    variables: { "--size": "28px", "--leading": "1.8", "--letters": "0.03em", "--words": "0.2em" },
  });
});

test("the sliders reach the defaults, WCAG 1.4.12 and the ends that Python accepts", () => {
  const python = JSON.parse(`{${read("src/dysfr/app/settings.py").match(/RANGES = \{(.+)\}/)[1].replaceAll("(", "[").replaceAll(")", "]")}}`);
  assert.deepEqual(Object.fromEntries(Object.entries(SLIDERS).map(([key, { min, max }]) => [key, [min, max]])), python);
  for (const [key, { min, max, step }] of Object.entries(SLIDERS)) {
    const steps = (DEFAULT_SETTINGS[key] - min) / step;
    assert.ok(DEFAULT_SETTINGS[key] <= max && Math.abs(steps - Math.round(steps)) < 1e-9, key);
  }
  assert.ok(SLIDERS.line_height.max >= 1.5 && SLIDERS.letter_spacing.max >= 0.12 && SLIDERS.word_spacing.max >= 0.16);
  assert.deepEqual([SLIDERS.line_height.show(1.8), SLIDERS.word_spacing.show(0.12), SLIDERS.font_size.show(20)], ["1,8", "12 %", "20"]);
});

test("a setting changes neither the text nor the decisions", () => {
  const session = createSession();
  const settings = createSettings(new Promise(() => {}));
  session.setText("Je sui la");
  const { request_id, revision } = session.begin();
  const edit = { id: "3:6:suis", start: 3, end: 6, original: "sui", replacement: "suis", kind: "ortografia", source: "lt:X", confidence: 1, alternatives: [], reason: "", explanation: "" };
  session.receive({ request_id, revision, stage: "base", status: "corrected", original: "Je sui la", applied: [edit], doubtful: [], refused_count: 0, replaced_span: null, timings_ms: {} });
  session.decide(session.shown.items[0], null);
  const before = JSON.stringify([session.resultText(), session.shown, session.phase, session.stale]);
  for (const patch of [{ theme: "contraste" }, { font_size: 40 }, { level: "fidele" }, { ...DEFAULT_SETTINGS }]) settings.update(patch);
  assert.equal(JSON.stringify([session.resultText(), session.shown, session.phase, session.stale]), before);
});

test("only the fonts that load are offered", async () => {
  const fonts = { load: async (font) => { if (font.includes("Lexend")) return [{}]; if (font.includes("Atkinson")) return []; throw new Error("missing"); } };
  assert.deepEqual(await loadable(fonts), ["lexend"]);
});

test("font files and their declarations go together", () => {
  const declared = [...css.matchAll(/url\("\.\.\/fonts\/([^"]+)"\)/g)].map(([, file]) => file).sort();
  const there = readdirSync(new URL("../../../ui/fonts/", import.meta.url), { recursive: true }).map((file) => file.replaceAll("\\", "/"));
  assert.deepEqual(there.filter((file) => file.endsWith(".woff2")).sort(), declared);
  for (const [folder, family] of Object.entries(FONTS)) {
    for (const weight of [400, 700]) assert.match(css, new RegExp(`@font-face \\{ font-family: "${family}"; font-weight: ${weight}; src: url\\("\\.\\./fonts/${folder}/`));
    assert.match(read(`ui/fonts/${folder}/OFL.txt`), /SIL Open Font License, Version 1\.1/);     // no font travels without its licence
  }
  assert.doesNotMatch(css, /local\("/);                 // the same letters in every computer
});
