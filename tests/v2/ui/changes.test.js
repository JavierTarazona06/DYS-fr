import assert from "node:assert/strict";
import { test } from "node:test";
import { around, current, describe, kindOf, learnable, options } from "../../../ui/changes.js";

const item = (over = {}, group = "applied", choice = undefined) => ({
  group, choice, at: null,
  edit: { start: 3, end: 6, original: "bau", replacement: "bal", alternatives: ["beau", "bau", "bal"], kind: "ortografia", explanation: "", ...over },
});
const labels = (i) => options(i).map(({ label, pressed }) => (pressed ? `[${label}]` : label));

test("a correction offers its word, the others and always the person's own", () => {
  assert.deepEqual(labels(item()), ["[bal]", "beau", "Garder mon mot : bau"]);
  assert.deepEqual(labels(item({}, "applied", null)), ["bal", "beau", "[Garder mon mot : bau]"]);
  assert.deepEqual(labels(item({}, "applied", "beau")), ["bal", "[beau]", "Garder mon mot : bau"]);
});

test("in a doubt nothing is chosen beforehand", () => {
  assert.deepEqual(labels(item({}, "doubtful")), ["bal", "beau", "Garder mon mot : bau"]);
  assert.deepEqual(["doubt", "kept", "corrected"], [undefined, null, "beau"].map((c) => kindOf(item({}, "doubtful", c))));
});

test("words added, words removed and long lists", () => {
  assert.deepEqual(labels(item({ original: "", replacement: ",", alternatives: [] })), ["[,]", "Ne rien ajouter"]);
  assert.deepEqual(labels(item({ original: "le", replacement: "", alternatives: [] }, "doubtful")), ["Enlever « le »", "Garder mon mot : le"]);
  assert.equal(options(item({ alternatives: [..."abcdefghij"] })).length, 6);
});

test("the description says it without colours", () => {
  assert.equal(describe(item()), "corrigé, vous aviez écrit bau");
  assert.equal(describe(item({}, "doubtful")), "à vérifier");
});

test("the context of a doubt stays in its line and is cut between words", () => {
  const text = "Une ligne.\nHier soir nous avons mangé du poisson avec toute la famille de Marie.";
  const start = text.indexOf("poisson");
  const { before, after } = around(text, { start, end: start + 7 }, 20);
  assert.equal(before, "… avons mangé du ");
  assert.equal(after, " avec toute la …");
  assert.deepEqual(around("poisson", { start: 0, end: 7 }), { before: "", after: "" });
  assert.deepEqual(around("a\npoisson\nb", { start: 2, end: 9 }), { before: "", after: "" });
});

test("only single words go to the dictionary", () => {
  assert.deepEqual(["Naël", "aujourd’hui", "peut-être", "par ce que", ",", "18h", ""].map(learnable), [true, true, true, false, false, false, false]);
});

test("a choice made on a card survives a better sentence that arrived meanwhile", () => {
  const old = item();
  const same = item({ replacement: "beau" });
  const wider = item({ start: 0, end: 6 });
  assert.equal(current([old], old, "beau"), old);
  assert.equal(current([same], old, "beau"), same);
  assert.equal(current([wider], old, null), wider);
  assert.equal(current([wider], old, "beau"), undefined);
});
