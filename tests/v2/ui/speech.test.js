import assert from "node:assert/strict";
import { test } from "node:test";
import { chooseVoice, createReader, mount, pieces } from "../../../ui/speech.js";

const FR = { name: "Hortense", lang: "fr-FR", localService: true, default: false };
const CA = { name: "Caroline", lang: "fr-CA", localService: true, default: false };
const EN = { name: "Zira", lang: "en-US", localService: true, default: true };
const ONLINE = { name: "Denise Online", lang: "fr-FR", localService: false, default: false };
const tick = (ms = 0) => new Promise((resolve) => setTimeout(resolve, ms));

/** Speaks when the test says so. Like the real one, `cancel` ends the sentence with an error. */
class FakeSynth extends EventTarget {
  constructor(voices) { super(); this.voices = voices; this.said = []; this.now = null; }
  getVoices() { return [...this.voices]; }
  speak(utterance) { this.said.push(utterance); this.now = utterance; }
  cancel() { const { now } = this; this.now = null; now?.onerror?.({ error: "canceled" }); }
  finish() { const { now } = this; this.now = null; now.onend(); }
}

function reader(synth, wait = 5) {
  const log = { states: [], problems: [] };
  const made = createReader(synth, (text) => ({ text }), {
    wait, onState: (reading) => log.states.push(reading), onProblem: (message) => log.problems.push(message),
  });
  return [made, log];
}

test("only a French voice of this computer, and the one of France first", () => {
  assert.equal(chooseVoice([EN, CA, ONLINE, FR]), FR);
  assert.equal(chooseVoice([EN, CA]), CA);
  assert.equal(chooseVoice([{ ...FR, lang: "fr_FR" }]).lang, "fr_FR");
  assert.equal(chooseVoice([EN, ONLINE]), null);
  assert.equal(chooseVoice([{ ...EN, lang: "fry-NL" }]), null);
});

test("the text is read by sentences, and nothing is lost in the long ones", () => {
  assert.deepEqual(pieces("Il est là. Tu viens ?\n\n— \nOui !"), ["Il est là.", "Tu viens ?", "Oui !"]);
  const long = `${"alors on est parti, ".repeat(40)}et voilà`;
  const parts = pieces(long);
  assert.ok(parts.length > 3 && parts.every((part) => part.length <= 220));
  assert.equal(parts.join(" "), long);
  assert.equal(pieces("a".repeat(500)).join(""), "a".repeat(500));
  assert.deepEqual(pieces("  \n … "), []);
});

test("reads to the end, a sentence after another", async () => {
  const synth = new FakeSynth([EN, FR]);
  const [made, log] = reader(synth);
  await made.read("Un. Deux.");
  assert.deepEqual([synth.said.length, synth.said[0].text, synth.said[0].voice, synth.said[0].lang], [1, "Un.", FR, "fr-FR"]);
  synth.finish();
  assert.ok(made.reading);
  synth.finish();
  assert.deepEqual([synth.said.map((u) => u.text), log.states, log.problems], [["Un.", "Deux."], [true, false], []]);
});

test("stop is silent and final, and one can start again", async () => {
  const synth = new FakeSynth([FR]);
  const [made, log] = reader(synth);
  await made.read("Un. Deux.");
  const old = synth.now;
  made.stop();
  old.onend();                                                  // arrives late
  assert.deepEqual([made.reading, synth.said.length, log.problems], [false, 1, []]);
  await made.read("Trois.");
  await made.read("Quatre.");                                   // a new reading replaces the old one
  assert.deepEqual([synth.now.text, made.reading, log.problems], ["Quatre.", true, []]);
});

test("without a French voice there is a message with the way out, and nothing is spoken", async () => {
  for (const voices of [[EN], [ONLINE], []]) {
    const synth = new FakeSynth(voices);
    const [made, log] = reader(synth);
    await made.read("Bonjour.");
    assert.deepEqual([made.reading, synth.said, log.states], [false, [], [true, false]]);
    assert.match(log.problems[0], /Aucune voix française.*Ajouter des voix/);
  }
  const [made, log] = reader(undefined);
  await made.read("Bonjour.");
  assert.equal(log.problems.length, 1);
});

test("the voices may arrive after the page, and a stop meanwhile counts", async () => {
  const synth = new FakeSynth([]);
  const [made] = reader(synth, 1000);
  const first = made.read("Bonjour.");
  await tick();
  synth.voices = [FR];
  synth.dispatchEvent(new Event("voiceschanged"));
  await first;
  assert.equal(synth.said.length, 1);

  const late = new FakeSynth([]);
  const [other, log] = reader(late, 10);
  const waiting = other.read("Bonjour.");
  other.stop();
  await waiting;
  assert.deepEqual([late.said, log.problems, other.reading], [[], [], false]);
});

test("a failure of the voice is told once", async () => {
  const synth = new FakeSynth([FR]);
  const [made, log] = reader(synth);
  await made.read("Un. Deux.");
  synth.now.onerror({ error: "synthesis-failed" });
  assert.deepEqual([made.reading, log.problems.length, synth.said.length], [false, 1, 1]);
});

test("the button: off without a result, reads what is shown, becomes « Arrêter » and obeys Escape", async () => {
  const root = new EventTarget();
  const button = Object.assign(new EventTarget(), { ownerDocument: root, disabled: true, innerHTML: "", classList: { toggle() {} } });
  const label = () => button.innerHTML.replace(/<svg.+<\/svg>/, "");
  const said = [];
  const listening = [];
  const session = {
    shown: null, phase: "idle", callback: null,
    subscribe(callback) { this.callback = callback; }, resultText: () => "Je suis là. Et toi ?",
  };
  const synth = new FakeSynth([FR]);
  const view = { speechSynthesis: synth, SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } } };
  const app = { session, say: (message) => said.push(message), elements: { listen: button }, minou: { set: (now) => listening.push(now.listening) } };
  mount(app, view);
  Object.assign(session, { shown: {}, phase: "done" }).callback();
  assert.equal(button.disabled, false);

  const click = async () => { button.dispatchEvent(new Event("click")); await tick(); };
  await click();
  assert.deepEqual([label(), synth.now.text], ["Arrêter", "Je suis là."]);
  await click();
  assert.deepEqual([label(), synth.now, listening], ["Écouter", null, [true, false]]);
  await click();
  app.stopReading();                                     // a card or the settings open
  assert.equal(label(), "Écouter");
  await click();
  root.dispatchEvent(Object.assign(new Event("keydown"), { key: "Escape" }));
  assert.equal(label(), "Écouter");
  await click();
  Object.assign(session, { phase: "correcting" }).callback();
  assert.deepEqual([label(), said], ["Écouter", []]);
});
