import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { FONTS, loadable, look, SLIDERS } from "../../../ui/comfort.js";
import { DEFAULT_SETTINGS } from "../../../ui/contracts.js";
import { createSession } from "../../../ui/session.js";
import { createSettings } from "../../../ui/settings.js";

const read = (path) => readFileSync(new URL(`../../../${path}`, import.meta.url), "utf8");
const css = read("ui/styles/themes.css");
const colours = (body) => Object.fromEntries([...body.matchAll(/--([\w-]+): ?(#[0-9a-f]{3,6}|transparent)\b/g)]
  .map(([, key, value]) => [key, value.length === 4 ? value.replace(/[0-9a-f]/g, "$&$&") : value]));
const first = colours(css.match(/\n:root \{([^}]+)\}/)[1]);        // « Crème »; the others say what changes
const themes = { creme: first, ...Object.fromEntries([...css.matchAll(/\[data-theme=(\w+)\] \{([^}]+)\}/g)].map(([, name, body]) => [name, { ...first, ...colours(body) }])) };

const channels = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
function luminance(rgb) {
  const [r, g, b] = rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(one, other) {
  const [low, high] = [luminance(one), luminance(other)].sort((a, b) => a - b);
  return (high + 0.05) / (low + 0.05);
}
test("the measure of contrast is the one of WCAG", () => {
  assert.equal(contrast([0, 0, 0], [255, 255, 255]), 21);
  assert.equal(contrast(channels("#767676"), channels("#ffffff")).toFixed(2), "4.54");
});

test("four themes, and none invents a name that the first one does not have", () => {
  assert.deepEqual(Object.keys(themes), ["creme", "clair", "sombre", "contraste"]);
  for (const theme of Object.values(themes)) assert.deepEqual(Object.keys(theme), Object.keys(first));
});

// What is written on what, as the styles use them.
const TEXTS = {
  ink: ["paper", "field", "page", "tint", "sky"], soft: ["paper", "field", "page", "tint"], accent: ["paper", "tint"], on: ["accent"],
  correct: ["correct-bg"], doubt: ["doubt-bg"], "correct-bg": ["correct"], "doubt-bg": ["doubt"], "chip-ink": ["chip"], "mint-ink": ["mint"], "off-ink": ["off"],
};
const SHAPES = { line: ["paper", "field"], focus: ["paper", "field", "page", "tint"], accent: ["field", "paper"], correct: ["field"], doubt: ["field"] };

for (const [name, theme] of Object.entries(themes)) {
  test(`WCAG 2.2 in ${name}`, () => {
    const weak = [];
    const check = (pairs, least) => {
      for (const [over, unders] of Object.entries(pairs)) for (const under of unders) {
        const ratio = contrast(channels(theme[over]), channels(theme[under]));
        if (ratio < least) weak.push(`${over} on ${under}: ${ratio.toFixed(2)} < ${least}`);
      }
    };
    check(TEXTS, name === "contraste" ? 7 : 4.5);           // AAA or AA
    check(SHAPES, 3);
    assert.deepEqual(weak, []);
  });
}

test("what the page wears comes only from the settings", () => {
  assert.deepEqual(look({ ...DEFAULT_SETTINGS, theme: "sombre", font_size: 28, word_spacing: 0.2 }), {
    data: { theme: "sombre", font: "lexend", large: false, calm: false },
    variables: { "--size": "28px", "--leading": "1.8", "--letters": "0.03em", "--words": "0.2em" },
  });
  const big = look({ ...DEFAULT_SETTINGS, font_size: 32, calm: true }).data;
  assert.deepEqual([big.large, big.calm, look(DEFAULT_SETTINGS, true).data.calm], [true, true, true]);     // Windows can ask for calm too
});

test("the sliders reach the defaults, WCAG 1.4.12 and the ends that Python accepts", () => {
  const python = JSON.parse(`{${read("src/dysfr/app/settings.py").match(/RANGES = \{(.+)\}/)[1].replaceAll("(", "[").replaceAll(")", "]")}}`);
  assert.deepEqual(Object.fromEntries(Object.entries(SLIDERS).map(([key, { min, max }]) => [key, [min, max]])), python);
  for (const [key, { min, max, step }] of Object.entries(SLIDERS)) {
    const steps = (DEFAULT_SETTINGS[key] - min) / step;
    assert.ok(DEFAULT_SETTINGS[key] <= max && Math.abs(steps - Math.round(steps)) < 1e-9, key);
  }
  assert.ok(SLIDERS.line_height.max >= 1.5 && SLIDERS.letter_spacing.max >= 0.12 && SLIDERS.word_spacing.max >= 0.16);
  assert.deepEqual([SLIDERS.line_height.show(1.8), SLIDERS.word_spacing.show(0.12), SLIDERS.font_size.show(20)], ["1,8", "12 %", "20 px"]);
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
