import assert from "node:assert/strict";
import { test } from "node:test";
import { current, describe, kindOf, learnable, options, title, touching } from "../../../ui/changes.js";

const item = (over = {}, group = "applied", choice = undefined) => ({
  group, choice, at: null,
  edit: { start: 3, end: 6, original: "bau", replacement: "bal", alternatives: ["beau", "bau", "bal"], kind: "ortografia", explanation: "", ...over },
});
const labels = (i) => options(i).map(({ label, pressed }) => (pressed ? `[${label}]` : label));

test("a correction offers its word, the others and always the person's own", () => {
  assert.deepEqual(labels(item()), ["[bal]", "beau", "Garder « bau »"]);
  assert.deepEqual(labels(item({}, "applied", null)), ["bal", "beau", "[Garder « bau »]"]);
  assert.deepEqual(labels(item({}, "applied", "beau")), ["bal", "[beau]", "Garder « bau »"]);
});

test("in a doubt nothing is chosen beforehand", () => {
  assert.deepEqual(labels(item({}, "doubtful")), ["bal", "beau", "Garder « bau »"]);
  assert.deepEqual(["doubt", "kept", "corrected"], [undefined, null, "beau"].map((c) => kindOf(item({}, "doubtful", c))));
});

test("words added, words removed and long lists", () => {
  assert.deepEqual(labels(item({ original: "", replacement: ",", alternatives: [] })), ["[,]", "Ne rien ajouter"]);
  assert.deepEqual(labels(item({ original: "le", replacement: "", alternatives: [] }, "doubtful")), ["Enlever « le »", "Garder « le »"]);
  assert.equal(options(item({ alternatives: [..."abcdefghij"] })).length, 6);
});

test("the description says it without colours", () => {
  assert.equal(describe(item()), "corrigé, tu avais écrit bau");
  assert.equal(describe(item({}, "doubtful")), "à vérifier");
});

test("the heading of a card, also for a comma and for a word too many", () => {
  assert.deepEqual([item(), item({}, "applied", "beau"), item({}, "doubtful"), item({}, "applied", null)].map(title),
    ["bau → bal", "bau → beau", "Tu pensais à « bau » ?", "Tu as gardé « bau »"]);
  const comma = { original: "", replacement: "," };
  assert.deepEqual([item(comma), item(comma, "doubtful"), item(comma, "applied", null)].map(title), ["Ajouté : « , »", "Il manque « , » ?", "Rien n’est ajouté"]);
  assert.equal(title(item({ original: "le", replacement: "" })), "Enlevé : « le »");
});

test("a mark keeps its full stop and its « l’ » on the same line", () => {
  assert.deepEqual([". Il fait l’", " de voir ", ",", "\u00a0!", ") et (", " «\u00a0", "-là. Les"].map((text) => touching(text)), [
    [".", " Il fait ", "l’"], ["", " de voir ", ""], [",", "", ""], ["\u00a0!", "", ""], [")", " et ", "("], ["", " ", "«\u00a0"], ["-", "là. Les", ""],
  ]);
  assert.deepEqual([touching("L’", false), touching(". Fin.", true, false), touching("aujourd’")], [["", "", "L’"], [".", " Fin.", ""], ["", "aujourd’", ""]]);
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
