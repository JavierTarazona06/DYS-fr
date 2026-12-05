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
  assert.ok(half.downloading && !half.get && half.note.includes("50 %"));
  assert.match(view({ ...model, state: "downloading" }, { ...off, verifying: true }).note, /Vérification/);
  const after = view({ ...model, state: "ready" }, off);
  assert.ok(after.ready && !after.get && after.note === "");
});

test("short of memory it is said, but not while the AI is already working", () => {
  const tight = { ...model, state: "ready", ram_ok: false };
  assert.match(view(tight, off).note, /mémoire/);
  assert.equal(view(tight, { enabled: true, advanced: "ready" }).note, "");
  assert.match(view({ ...tight, ram_ok: true }, { enabled: true, advanced: "failed" }).note, /pas pu démarrer/);
});

test("the bridge says when the AI starts and ends reading, even if it is cancelled", async () => {
  const bridge = createFakeBridge({ delayMs: 1, advancedDelayMs: 5 });
  const seen = [];
  bridge.onEvent((event) => seen.push(event.type === "status" ? event.advanced : event.result.stage));
  await bridge.correct({ request_id: "a", revision: 1, text: "Il fait bau. Je sui là.", level: "equilibre" });
  await new Promise((resolve) => setTimeout(resolve, 60));
  assert.deepEqual(seen, ["ready", "base", "working", "advanced", "advanced", "ready"]);
  await bridge.correct({ request_id: "b", revision: 2, text: "Il fait bau.", level: "equilibre" });
  await new Promise((resolve) => setTimeout(resolve, 3));
  await bridge.cancel("b");
  await new Promise((resolve) => setTimeout(resolve, 40));
  assert.equal(seen.at(-1), "ready");
});
