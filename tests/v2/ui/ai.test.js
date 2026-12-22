import assert from "node:assert/strict";
import { test } from "node:test";
import { view } from "../../../ui/ai.js";
import { createFakeBridge } from "../../../ui/bridge.fake.js";

const model = { id: "m", label: "M", size_bytes: 2_489_757_856, state: "absent", ram_ok: true };
const off = { enabled: false, advanced: "off" };

test("without the program that runs it, nothing is offered", () => {
  assert.deepEqual(view(undefined, off), { hidden: true });
});

test("first the download with its size, then the box", () => {
  const before = view(model, off);
  assert.equal(before.button, "Télécharger l’IA (2,5 Go)");
  assert.ok(before.get && !before.ready && before.note === "");
  const half = view({ ...model, state: "downloading" }, { ...off, received: 1_244_878_928 });
  assert.ok(half.downloading && !half.get && half.progress.includes("50 %"));
  assert.ok(!half.note.includes("%"));                     // a screen reader is not told every step
  assert.match(view({ ...model, state: "downloading" }, { ...off, verifying: true }).note, /Vérification/);
  const after = view({ ...model, state: "ready" }, off);
  assert.ok(after.ready && !after.get && /désactivée/.test(after.note));
  assert.match(view({ ...model, state: "ready" }, { enabled: true, advanced: "ready" }).note, /est prête/);
});

test("a download that was stopped says how far it got, and goes on from there", () => {
  const stopped = view(model, { ...off, received: 1_000_000_000, end: "cancelled" });
  assert.deepEqual([stopped.note, stopped.button], ["Téléchargement en pause à 40 %. Tu peux le reprendre ici.", "Reprendre le téléchargement"]);
  const lost = view(model, { ...off, end: "failed" });
  assert.match(lost.note, /n’a pas marché/);
  assert.match(lost.button, /^Télécharger/);
});

test("short of memory it is said, but not while the AI is already working", () => {
  const tight = { ...model, state: "ready", ram_ok: false };
  assert.match(view(tight, off).note, /mémoire/);
  assert.match(view(tight, { enabled: true, advanced: "ready" }).note, /est prête/);
  assert.match(view({ ...tight, ram_ok: true }, { enabled: true, advanced: "failed" }).note, /pas pu démarrer/);
});

test("the bridge says when the AI starts and ends reading, even if it is cancelled", async () => {
  const bridge = createFakeBridge({ delayMs: 1, advancedDelayMs: 5 });
  const seen = [];
  let wake = () => {};
  bridge.onEvent((event) => {
    seen.push(event.type === "status" ? event.advanced : event.result.stage);
    wake();
  });
  const reach = async (done) => {                          // not a fixed time: a busy computer takes longer
    while (!done()) await new Promise((resolve) => { wake = resolve; });
  };
  await bridge.correct({ request_id: "a", revision: 1, text: "Il fait bau. Je sui là.", level: "equilibre" });
  await reach(() => seen.length > 1 && seen.at(-1) === "ready");
  assert.deepEqual(seen.splice(0), ["ready", "base", "working", "advanced", "advanced", "ready"]);
  await bridge.correct({ request_id: "b", revision: 2, text: "Il fait bau.", level: "equilibre" });
  await reach(() => seen.at(-1) === "working");
  await bridge.cancel("b");
  await reach(() => seen.at(-1) === "ready");
  assert.deepEqual(seen, ["base", "working", "ready"]);
});
