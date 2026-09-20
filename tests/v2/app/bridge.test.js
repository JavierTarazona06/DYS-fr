import assert from "node:assert/strict";
import { test } from "node:test";
import { connect, dispatch } from "../../../ui/bridge.js";
import { BRIDGE_CALLS } from "../../../ui/contracts.js";

test("in a normal browser the bridge is the fake one", async () => {
  const bridge = await connect(/** @type {any} */ ({}));
  assert.equal((await bridge.status()).engine, "ready");
});

test("in pywebview it waits for the api, forwards calls and keeps early events", async () => {
  const calls = [];
  const host = new EventTarget();
  host.chrome = { webview: {} };
  const pending = connect(/** @type {any} */ (host));
  host.__dysfr_dispatch({ type: "status", engine: "starting", advanced: "off" });
  host.pywebview = { api: Object.fromEntries(BRIDGE_CALLS.map((name) => [name, async (...args) => { calls.push([name, ...args]); return name; }])) };
  host.dispatchEvent(new Event("pywebviewready"));
  const bridge = await pending;

  const seen = [];
  const stop = bridge.onEvent((event) => seen.push(event.engine));
  dispatch({ type: "status", engine: "ready", advanced: "off" });
  stop();
  assert.deepEqual(seen, ["starting", "ready"]);
  assert.equal(await bridge.dictionary_add("Naël"), "dictionary_add");
  assert.deepEqual(calls, [["dictionary_add", "Naël"]]);
});
