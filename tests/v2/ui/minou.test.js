import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { DEFAULT_SETTINGS } from "../../../ui/contracts.js";
import { scene } from "../../../ui/mascot.js";
import { cityscape, minou, outfit, tile, WARDROBE } from "../../../ui/minou.js";
import { countWords } from "../../../ui/writing.js";

const MOODS = ["ready", "thinking", "done", "doubt", "listen"];

test("Python keeps the same wardrobe, and the first Minou is in it", () => {
  const python = readFileSync(new URL("../../../src/dysfr/app/settings.py", import.meta.url), "utf8");
  for (const [piece, choices] of Object.entries(WARDROBE)) {
    const names = python.match(new RegExp(`"pet_${piece}": \\(([^)]+)\\)`))[1].match(/\w+/g);
    assert.deepEqual(Object.keys(choices), names, piece);
    assert.ok(names.includes(DEFAULT_SETTINGS[`pet_${piece}`]));
  }
});

test("it wears what the settings say, and the first clothes when they say nonsense", () => {
  assert.deepEqual(outfit({ pet_glasses: "square", pet_hat: "beret", pet_coat: "ginger" }), { glasses: "square", hat: "beret", coat: "ginger" });
  assert.deepEqual(outfit({ pet_glasses: "constructor", pet_coat: 3 }), { glasses: "round", hat: "none", coat: "violet" });
});

test("every Minou can be drawn, in every face and every theme", () => {
  const drawings = [];
  for (const mood of MOODS) for (const glasses of Object.keys(WARDROBE.glasses)) for (const hat of Object.keys(WARDROBE.hat)) for (const coat of Object.keys(WARDROBE.coat)) {
    for (const ledge of [true, false]) drawings.push(minou(mood, ledge, { glasses, hat, coat }));
  }
  assert.equal(new Set(drawings).size, 5 * 3 * 3 * 4 * 2);              // and no two are the same
  for (const theme of ["creme", "clair", "sombre"]) drawings.push(cityscape("banner", theme), cityscape("portrait", theme));
  for (const [piece, choices] of Object.entries(WARDROBE)) for (const id of Object.keys(choices)) drawings.push(tile(piece, id));
  for (const svg of drawings) assert.doesNotMatch(svg, /undefined|NaN|null/);
  assert.equal(cityscape("banner", "contraste"), "");                   // nothing behind the text
});

test("its face and its words follow what happens", () => {
  const calm = { engine: "ready", phase: "idle", text: false, shown: false, stale: false, marks: 0, open: 0, asking: false, listening: false };
  const done = { ...calm, phase: "done", text: true, shown: true };
  const cases = [
    [calm, "ready", /écrit ensemble/], [{ ...calm, text: true }, "ready", /rythme/], [{ ...calm, phase: "correcting" }, "thinking", /réfléchit/],
    [{ ...done, marks: 3, open: 1 }, "ready", /relit/], [{ ...done, marks: 3 }, "done", /prêt/], [done, "done", /À toi/],
    [{ ...done, marks: 3, open: 1, asking: true }, "doubt", /doute/], [{ ...done, listening: true }, "listen", /écoute/],
    [{ ...done, stale: true }, "ready", /changé/], [{ ...calm, phase: "failed" }, "doubt", /souci/], [{ ...calm, engine: "failed" }, "doubt", /souci/],
  ];
  for (const [now, mood, title] of cases) {
    const [face, said, words] = scene(now);
    assert.ok(MOODS.includes(face) && words);
    assert.equal(face, mood, said);
    assert.match(said, title);
  }
});

test("words are counted as in French: « ciel ! » is one", () => {
  assert.deepEqual(["", "  \n", "Bonjour", "Le ciel !", "« Oui » — dit-il : 3 fois ?"].map(countWords), [0, 0, 1, 2, 4]);
});
