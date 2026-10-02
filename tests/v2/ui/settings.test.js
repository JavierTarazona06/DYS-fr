import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_SETTINGS } from "../../../ui/contracts.js";
import { createSettings } from "../../../ui/settings.js";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

test("settings act at once, are saved together and what the person changed wins over the disk", async () => {
  const saved = [];
  let open;
  const settings = createSettings(new Promise((resolve) => { open = resolve; }), 5);
  settings.update({ font_size: 26 });
  assert.equal(settings.value.font_size, 26);
  open({ settings_get: async () => ({ ...DEFAULT_SETTINGS, font_size: 18, theme: "sombre" }), settings_set: async (patch) => { saved.push(patch); } });
  await settings.loaded;
  assert.deepEqual([settings.value.font_size, settings.value.theme], [26, "sombre"]);
  for (const line_height of [1.9, 2, 2.1]) settings.update({ line_height });
  await sleep(30);
  assert.deepEqual(saved, [{ font_size: 26, line_height: 2.1 }]);
});

test("a failed save is tried again with the next change", async () => {
  const saved = [];
  let broken = true;
  const settings = createSettings(Promise.resolve({
    settings_get: async () => ({}),
    settings_set: async (patch) => { if (broken) throw new Error("disk"); saved.push(patch); },
  }), 1);
  settings.update({ theme: "clair" });
  await sleep(15);
  broken = false;
  settings.update({ font_size: 22 });
  await sleep(15);
  assert.deepEqual(saved, [{ theme: "clair", font_size: 22 }]);
});
