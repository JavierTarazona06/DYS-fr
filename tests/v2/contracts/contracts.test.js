// The 6 fixtures, seen from JavaScript. test_contracts.py checks the same files from Python.
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { BRIDGE_CALLS, checkResult, render } from "../../../ui/contracts.js";
import { createFakeBridge } from "../../../ui/bridge.fake.js";

const folder = new URL("../../../contracts/fixtures/", import.meta.url);
const fixtures = readdirSync(folder).sort().map((name) => JSON.parse(readFileSync(new URL(name, folder), "utf8")));

/** Collects events until `done` says so. */
function collect(bridge, done) {
  return new Promise((resolve) => {
    const seen = [];
    const stop = bridge.onEvent((event) => {
      seen.push(event);
      if (done(event)) { stop(); resolve(seen); }
    });
  });
}

test("there are six fixtures", () => assert.equal(fixtures.length, 6));

for (const { name, request, wire_events, rendered } of fixtures) {
  test(`fixture ${name}`, () => {
    let shown = [];
    const results = wire_events.filter((e) => e.type === "result").map((e) => e.result);
    assert.equal(results.length, rendered.length);
    results.forEach((result, i) => {
      checkResult(result);
      assert.equal(result.original, request.text);
      const [low, high] = result.replaced_span ?? [0, request.text.length];
      shown = [...shown.filter((e) => e.end <= low || e.start >= high), ...result.applied];
      assert.equal(render(request.text, shown), rendered[i]);
    });
  });
}

test("the fake bridge replays the simple, emoji and advanced fixtures", async () => {
  for (const { request, wire_events, rendered } of [fixtures[0], fixtures[1], fixtures[5]]) {
    const bridge = createFakeBridge({ delayMs: 1, advancedDelayMs: 1, advanced: rendered.length > 1 });
    const last = wire_events.at(-1).result.stage === "base" ? "base" : "advanced";
    const lastSpan = wire_events.at(-1).result.replaced_span;
    const events = collect(bridge, (e) => e.type === "result" && e.result.stage === last
      && (!lastSpan || e.result.replaced_span[1] === lastSpan[1]));
    assert.deepEqual(await bridge.correct(request), { accepted: true });
    const results = (await events).filter((e) => e.type === "result").map((e) => e.result);
    results.forEach(checkResult);
    assert.deepEqual(results[0].applied.map((e) => e.id), wire_events.find((e) => e.type === "result").result.applied.map((e) => e.id));
    assert.deepEqual(results.at(-1).applied.map((e) => e.id), wire_events.at(-1).result.applied.map((e) => e.id));
  }
});

test("the fake bridge fails and cancels like the real one", async () => {
  const { request } = fixtures[3];
  const broken = createFakeBridge({ delayMs: 1, fail: true });
  const events = collect(broken, (e) => e.type === "result");
  await broken.correct(request);
  assert.deepEqual((await events).map((e) => e.type), ["status", "error", "result"]);

  const bridge = createFakeBridge({ delayMs: 5 });
  const seen = [];
  bridge.onEvent((e) => seen.push(e.type));
  await bridge.correct(request);
  await bridge.cancel(request.request_id);
  await new Promise((resolve) => setTimeout(resolve, 30));
  assert.deepEqual(seen, ["status"]);
});

test("the fake bridge has every call, and settings and dictionary keep their state", async () => {
  const bridge = createFakeBridge({ delayMs: 1 });
  for (const call of [...BRIDGE_CALLS, "onEvent"]) assert.equal(typeof bridge[call], "function", call);
  assert.equal((await bridge.settings_set({ theme: "sombre" })).font, "lexend");
  assert.equal((await bridge.settings_get()).theme, "sombre");
  await bridge.dictionary_add("Naël");
  assert.deepEqual(await bridge.dictionary_add("Naël"), ["Naël"]);
  assert.deepEqual(await bridge.dictionary_remove("Naël"), []);
  const done = collect(bridge, (e) => e.type === "download_progress" && e.state === "done");
  assert.deepEqual(await bridge.models_download("fake-1b"), { accepted: true });
  await done;
  assert.equal((await bridge.models_status())[0].state, "ready");
});
